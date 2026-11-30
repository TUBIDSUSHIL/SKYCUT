"""Step 4: style profile + transcript + script -> EditPlan (camera, graphics, captions) and a written brief.

The model writes the plan; this module then checks it so the renderer never
gets impossible timings: graphics are clamped to the video, snapped to word
starts, kept apart, and given a minimum hold.
"""
from __future__ import annotations

import json

from app.schemas import TEMPLATE_LIST, CameraKey, EditPlan, Graphic, StyleProfile, Word
from app.services.catalog import catalog_text
from app.services.llm import get_llm

PLAN_SYSTEM = """You are the editor. Plan the edit of a talking-head video in the given style profile.
You get: the style profile (JSON), the template catalog, the transcript as "index|start|end|word" lines, the script, and the user's notes.

Templates available:
{catalog}

Rules:
- Every time you write (start, end, at, t, draw_at, label_at) must come from the transcript word timings. Graphics start on the word they illustrate.
- Follow the profile's pacing: about one graphic every {every}s, each held at least {hold}s. Leave long stretches of plain talking head.
- Put numbers on screen ONLY if they appear in the script, the transcript or the user's notes. If a graphic needs data you do not have, skip it and add a flag.
- kinetic_card words: one entry per spoken word with that word's start time; set hide_captions true.
- side_chart / icon_tags / big_number / agenda_list sit beside the speaker: add camera keys with mode "shift_right" (graphic on the left) for their duration when the profile uses side shifts.
- Camera: keys {{t, z, mode, cut}}. Zoom style "{zoom}". Slow drift between 1.00 and {drift_max:.2f} on plain talking head; ease to about {emph:.2f} on key lines (0.4 s in, hold, 0.6 s out). A mode change is always a cut.
- brief_markdown: a short editing brief for a human editor: a table "Time | Line | What happens | On screen" plus anything the user must confirm.
Return JSON: {{"camera":[...], "graphics":[{{"id","template","start","end","params","hide_captions","note"}}], "brief_markdown": str, "flags": [str]}}"""


def _words_table(words: list[Word]) -> str:
    return "\n".join(f"{i}|{w.s:.2f}|{w.e:.2f}|{w.w}" for i, w in enumerate(words))


def plan_edit(profile: StyleProfile, words: list[Word], duration: float, script: str, notes: str = "",
              anchor: tuple[float, float] = (960, 420)) -> EditPlan:
    llm = get_llm()
    th = profile.talking_head
    system = PLAN_SYSTEM.format(catalog=catalog_text(), every=profile.pacing_graphic_every_s, hold=profile.min_hold_s,
                                zoom=th.zoom_style, drift_max=1 + th.drift_amount, emph=th.emphasis_zoom)
    parts = ["Style profile:\n" + profile.model_dump_json(),
             f"Video duration: {duration:.2f}s",
             "Transcript (index|start|end|word):\n" + _words_table(words),
             "Script:\n" + (script or "(none)"),
             "User notes:\n" + (notes or "(none)")]
    data = llm.json(system, parts, task="edit_plan")
    plan = EditPlan(duration=duration, anchor=anchor, words=words, captions=profile.captions, grade=profile.grade,
                    audio=profile.audio, tokens=profile.tokens,
                    camera=[CameraKey(**k) for k in data.get("camera", []) if "t" in k],
                    graphics=[Graphic(**g) for g in data.get("graphics", []) if g.get("template") in TEMPLATE_LIST],
                    brief_markdown=data.get("brief_markdown", ""), flags=list(data.get("flags", [])))
    return sanitize(plan, profile)


def sanitize(plan: EditPlan, profile: StyleProfile | None = None) -> EditPlan:
    hold = profile.min_hold_s if profile else 3.0
    starts = [w.s for w in plan.words]

    def snap(t: float) -> float:
        if not starts:
            return t
        best = min(starts, key=lambda s: abs(s - t))
        return best if abs(best - t) <= 0.4 else t

    out, seen = [], set()
    for g in sorted(plan.graphics, key=lambda g: g.start):
        g.start = max(0.0, min(snap(g.start), plan.duration - 0.5))
        g.end = min(max(g.end, g.start + hold), plan.duration)
        if out and g.start < out[-1].end:                # no overlapping graphics
            if g.end - out[-1].end < 1.5:
                plan.flags.append(f"Dropped '{g.id}': it overlapped '{out[-1].id}'.")
                continue
            g.start = out[-1].end
        if g.template == "kinetic_card":
            g.hide_captions = True
        gid, n = g.id or g.template, 2
        while gid in seen:
            gid = f"{g.id}_{n}"; n += 1
        g.id = gid; seen.add(gid)
        out.append(g)
    plan.graphics = out
    cam = sorted((k for k in plan.camera if 0 <= k.t <= plan.duration + 0.5), key=lambda k: k.t)
    for k in cam:
        k.z = min(max(k.z, 1.0), 1.45)
    if not cam:
        cam = default_camera(plan, profile)
    plan.camera = cam
    return plan


def default_camera(plan: EditPlan, profile: StyleProfile | None) -> list[CameraKey]:
    """Gentle alternating push-in / pull-out, with side shifts under beside-the-speaker graphics."""
    drift = profile.talking_head.drift_amount if profile else 0.05
    side = {"side_chart", "icon_tags", "big_number", "agenda_list"}
    keys, t, i = [CameraKey(t=0, z=1.0)], 0.0, 0
    shifts = [g for g in plan.graphics if g.template in side]
    while t < plan.duration:
        nxt = min(t + 6.0, plan.duration)
        g = next((g for g in shifts if t <= g.start < nxt), None)
        if g:
            keys += [CameraKey(t=g.start, z=1.28, mode="shift_right"), CameraKey(t=g.end - 0.01, z=1.33, mode="shift_right"),
                     CameraKey(t=g.end, z=1.04)]
            t = g.end
            continue
        i += 1
        keys.append(CameraKey(t=nxt, z=1.0 + (drift if i % 2 else 0.0)))
        t = nxt
    return keys
