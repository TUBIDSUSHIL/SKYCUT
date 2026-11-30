"""Job bodies. Each job updates its Job row (stage, progress, error, result)."""
from __future__ import annotations

import traceback
from pathlib import Path

from sqlmodel import select

from app.config import settings
from app.db import Job, Project, Reference, Render, init_db, project_dir, session
from app.jobs import progress_cb, update
from app.schemas import EditPlan, StyleProfile, Word


def run_job(job_id: str) -> None:
    init_db()
    with session() as s:
        job = s.get(Job, job_id)
    if not job:
        return
    update(job_id, status="running", progress=0)
    try:
        result = HANDLERS[job.kind](job, progress_cb(job_id)) or {}
        update(job_id, status="done", progress=1, result=result)
    except Exception as e:  # report every failure to the UI
        update(job_id, status="error", error=f"{type(e).__name__}: {e}")
        traceback.print_exc()


def _save(obj) -> None:
    with session() as s:
        s.add(obj); s.commit()


# ------------------------------------------------------------- references
def ingest_one(ref: Reference, cb) -> None:
    from app.services import frames, youtube
    d = project_dir(ref.project_id) / "refs" / ref.id
    try:
        if ref.kind == "youtube":
            ref.status = "downloading"; _save(ref)
            info = youtube.download(ref.source, d, settings.reference_max_minutes)
            ref.video_path, ref.captions_path = info["video"], info["captions"]
            ref.title = ref.title or info["title"]
        ref.status = "sampling"; _save(ref)
        fr = frames.sample(Path(ref.video_path), d / "frames", settings.frame_every_s)
        ref.sheets = frames.contact_sheets(fr, d / "sheets")
        ref.status, ref.error = "ready", ""
    except Exception as e:
        ref.status, ref.error = "error", str(e)[:500]
    _save(ref)


def ingest_reference(job: Job, cb):
    with session() as s:
        ref = s.get(Reference, job.args["reference_id"])
    ingest_one(ref, cb)
    if ref.status == "error":
        raise RuntimeError(ref.error)
    return {"reference_id": ref.id}


def resolve_channel(job: Job, cb):
    from app.services import youtube
    vids = youtube.list_channel(job.args["channel"], int(job.args.get("limit", 3)))
    refs = []
    for v in vids:
        ref = Reference(project_id=job.project_id, source=v["url"], title=v["title"], kind="youtube")
        _save(ref); refs.append(ref)
    for i, ref in enumerate(refs):
        cb("references", i / max(len(refs), 1))
        ingest_one(ref, cb)
    return {"reference_ids": [r.id for r in refs]}


# ------------------------------------------------------------- style
def analyze(job: Job, cb):
    from app.services.style import analyze_reference, build_profile
    from app.services.transcribe import vtt_text
    with session() as s:
        proj = s.get(Project, job.project_id)
        refs = [r for r in s.exec(select(Reference).where(Reference.project_id == job.project_id)).all()
                if r.include and r.status in ("ready", "analysed")]
    if not refs:
        raise RuntimeError("Add at least one reference video first")
    notes = []
    for i, r in enumerate(refs):
        if not r.notes or job.args.get("refresh"):
            caps = vtt_text(Path(r.captions_path)) if r.captions_path else None
            r.notes = analyze_reference(r.id, r.title or r.source, r.sheets or [], caps,
                                        progress=lambda p: cb("analysing references", (i + p) / len(refs) * 0.85))
            r.status = "analysed"; _save(r)
        notes.append(r.notes)
    cb("building style profile", 0.9)
    profile = build_profile(notes, proj.name + " style", proj.audience)
    proj.style_profile, proj.style_approved = profile.model_dump(), False
    proj.plan_approved = False
    _save(proj)
    return {"elements": len(profile.elements)}


# ------------------------------------------------------------- raw footage
def transcribe(job: Job, cb):
    from app.render.pipeline import probe_duration
    from app.services.transcribe import transcribe_words
    with session() as s:
        proj = s.get(Project, job.project_id)
    if not proj.raw_video:
        raise RuntimeError("Upload the raw video first")
    cb("transcribing", 0.1)
    words = transcribe_words(Path(proj.raw_audio or proj.raw_video))
    proj.words = [w.model_dump() for w in words]
    proj.duration = probe_duration(Path(proj.raw_video))
    _save(proj)
    return {"words": len(words), "duration": proj.duration}


def plan(job: Job, cb):
    from app.services.planner import plan_edit
    with session() as s:
        proj = s.get(Project, job.project_id)
    if not (proj.style_profile and proj.style_approved):
        raise RuntimeError("Approve the style profile first")
    if not proj.words:
        raise RuntimeError("Transcribe the raw video first")
    cb("planning", 0.2)
    p = plan_edit(StyleProfile(**proj.style_profile), [Word(**w) for w in proj.words], proj.duration,
                  proj.script, job.args.get("feedback") or proj.notes, (proj.anchor_x, proj.anchor_y))
    proj.plan, proj.plan_approved = p.model_dump(), False
    _save(proj)
    return {"graphics": len(p.graphics), "flags": p.flags}


def preview(job: Job, cb):
    from app.render.pipeline import preview_stills
    with session() as s:
        proj = s.get(Project, job.project_id)
    d = project_dir(proj.id) / "previews" / job.id
    stills = preview_stills(EditPlan(**proj.plan), Path(proj.raw_video), d, [float(t) for t in job.args["times"]])
    root = project_dir(proj.id)
    return {"stills": [str(p.relative_to(root)) for p in stills]}


def render(job: Job, cb):
    from app.render.pipeline import render as do_render
    with session() as s:
        proj = s.get(Project, job.project_id)
    if not proj.plan_approved:
        raise RuntimeError("Approve the edit plan first")
    rnd = Render(project_id=proj.id, job_id=job.id, status="running", plan_snapshot=proj.plan)
    _save(rnd)
    root = project_dir(proj.id)
    out = root / "renders" / f"{rnd.id}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        do_render(EditPlan(**proj.plan), Path(proj.raw_video), out, root / "work" / rnd.id,
                  Path(proj.raw_audio) if proj.raw_audio else None, progress=cb)
        rnd.status, rnd.path = "done", str(out.relative_to(root))
    except Exception:
        rnd.status = "error"; _save(rnd); raise
    _save(rnd)
    return {"render_id": rnd.id, "path": rnd.path}


HANDLERS = {"ingest_reference": ingest_reference, "resolve_channel": resolve_channel, "analyze": analyze,
            "transcribe": transcribe, "plan": plan, "preview": preview, "render": render}
