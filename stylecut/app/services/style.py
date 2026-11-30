"""Step 2: reference videos -> per-video notes -> one editable StyleProfile."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from app.schemas import TEMPLATE_LIST, StyleProfile
from app.services.catalog import catalog_text
from app.services.llm import get_llm

NOTES_SYSTEM = """You are a senior YouTube video editor studying a reference video so another editor can copy its editing style.
You see contact sheets: 3x3 grids of frames, each tile labelled with its timestamp (m:ss.s) in yellow.
Describe only what is visible. Never guess a person's identity. Timestamps must be ones printed on tiles.
Return JSON:
{
 "talking_head": {"framing": str, "zoom": "none|cut punch-ins|smooth push-ins|both", "side_shift": bool, "dimming": bool, "notes": str},
 "captions": {"present": bool, "style": "text_only|boxed|word_highlight|none", "position": str, "notes": str},
 "palette": {"canvas": "#hex", "panel": "#hex", "ink": "#hex", "accent": "#hex", "notes": str},
 "typography": {"headline": str, "body": str, "notes": str},
 "elements": [{"kind": one of %s or "other", "name": str, "description": str, "t": [seconds, ...], "how_it_animates": str}],
 "b_roll": str, "transitions": str, "pacing": {"graphic_every_s": number, "notes": str},
 "summary": str
}""" % TEMPLATE_LIST

PROFILE_SYSTEM = """You turn notes about several reference videos into ONE editing style profile that a renderer can execute.
Only these graphic templates exist (with their params):
{catalog}

Rules:
- Map each recurring element in the notes to the closest template. Drop elements no template can make, and list them in "notes" so the user knows.
- Keep each element's reference timestamps as {{"reference_id": "<id>", "t": seconds, "note": str}}.
- Colours as hex. Fonts: name the closest Google Font.
- talking_head.zoom_style is "smooth" for push-ins, "cut" for hard punch-ins.
- Fill audience_notes with adjustments if the user's audience note asks for them.
Return JSON matching this JSON Schema exactly:
{schema}"""


def analyze_reference(ref_id: str, title: str, sheets: list[dict], captions_text: str | None,
                      progress: Callable[[float], None] = lambda p: None) -> dict:
    llm = get_llm()
    merged: dict = {"reference_id": ref_id, "title": title, "chunks": []}
    batches = [sheets[i:i + 4] for i in range(0, len(sheets), 4)] or [[]]
    for i, batch in enumerate(batches):
        parts: list = [f"Reference '{title}' (id {ref_id}), contact sheets {i * 4 + 1} to {i * 4 + len(batch)} of {len(sheets)}."]
        if captions_text and i == 0:
            parts.append("Spoken words with timestamps (for context only):\n" + captions_text[:6000])
        parts += [Path(s["path"]) for s in batch]
        merged["chunks"].append(llm.json(NOTES_SYSTEM, parts, task="reference_notes"))
        progress((i + 1) / len(batches))
    return merged


def build_profile(notes: list[dict], name: str, audience: str = "") -> StyleProfile:
    llm = get_llm()
    system = PROFILE_SYSTEM.format(catalog=catalog_text(), schema=json.dumps(StyleProfile.model_json_schema()))
    parts = [f"Profile name: {name}", f"Audience note from the user: {audience or 'none'}",
             "Reference notes:\n" + json.dumps(notes)[:60000]]
    data = llm.json(system, parts, task="style_profile")
    data.setdefault("name", name)
    data["elements"] = [e for e in data.get("elements", []) if e.get("template") in TEMPLATE_LIST]
    return StyleProfile.model_validate(data)
