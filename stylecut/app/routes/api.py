"""REST API. Every step writes JSON the user can read, edit and approve before the next step runs."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlmodel import select

from app.auth import COOKIE, MAX_AGE, check_pw, current_user, hash_pw, make_token
from app.config import settings
from app.db import Job, Project, Reference, Render, User, project_dir, session
from app.jobs import enqueue
from app.schemas import EditPlan, StyleProfile
from app.services.catalog import template_docs

api = APIRouter(prefix="/api")


# ------------------------------------------------------------------ auth
class Creds(BaseModel):
    email: str
    password: str


def _login(resp: Response, user: User) -> dict:
    resp.set_cookie(COOKIE, make_token(user.id), max_age=MAX_AGE, httponly=True, samesite="lax",
                    secure=settings.base_url.startswith("https"))
    return {"id": user.id, "email": user.email}


@api.post("/auth/register")
def register(c: Creds, resp: Response):
    if not settings.allow_signup:
        raise HTTPException(403, "Sign-up is closed")
    email = c.email.strip().lower()
    if "@" not in email or len(c.password) < 8:
        raise HTTPException(400, "Use a valid email and a password of at least 8 characters")
    with session() as s:
        if s.exec(select(User).where(User.email == email)).first():
            raise HTTPException(409, "That email already has an account")
        user = User(email=email, pw_hash=hash_pw(c.password))
        s.add(user); s.commit(); s.refresh(user)
    return _login(resp, user)


@api.post("/auth/login")
def login(c: Creds, resp: Response):
    with session() as s:
        user = s.exec(select(User).where(User.email == c.email.strip().lower())).first()
    if not user or not check_pw(c.password, user.pw_hash):
        raise HTTPException(401, "Wrong email or password")
    return _login(resp, user)


@api.post("/auth/logout")
def logout(resp: Response):
    resp.delete_cookie(COOKIE)
    return {"ok": True}


@api.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email}


# ------------------------------------------------------------------ helpers
def _project(pid: str, user: User) -> Project:
    with session() as s:
        p = s.get(Project, pid)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Project not found")
    return p


def _save(obj):
    with session() as s:
        s.add(obj); s.commit(); s.refresh(obj)
    return obj


def _rel(p: Project, path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    try:
        return str(Path(path).relative_to(project_dir(p.id)))
    except ValueError:
        return path


def _store_upload(p: Project, f: UploadFile, sub: str) -> str:
    safe = Path(f.filename or "upload.bin").name.replace(" ", "_")
    dest = project_dir(p.id) / sub / safe
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as out:
        shutil.copyfileobj(f.file, out, length=1024 * 1024)
    return str(dest)


def _project_out(p: Project) -> dict[str, Any]:
    with session() as s:
        refs = s.exec(select(Reference).where(Reference.project_id == p.id).order_by(Reference.created)).all()
        jobs = s.exec(select(Job).where(Job.project_id == p.id).order_by(Job.created.desc()).limit(20)).all()
        renders = s.exec(select(Render).where(Render.project_id == p.id).order_by(Render.created.desc())).all()
    return {
        "id": p.id, "name": p.name, "audience": p.audience,
        "references": [{"id": r.id, "source": r.source, "kind": r.kind, "title": r.title, "status": r.status,
                        "error": r.error, "include": r.include, "analysed": bool(r.notes),
                        "sheets": [{"n": i, "times": sh["times"]} for i, sh in enumerate(r.sheets or [])]} for r in refs],
        "style_profile": p.style_profile, "style_approved": p.style_approved,
        "raw_video": _rel(p, p.raw_video), "raw_audio": _rel(p, p.raw_audio), "script": p.script, "notes": p.notes,
        "duration": p.duration, "anchor": [p.anchor_x, p.anchor_y], "transcribed": bool(p.words),
        "transcript": " ".join(w["w"] for w in (p.words or []))[:20000],
        "plan": p.plan, "plan_approved": p.plan_approved,
        "jobs": [j.model_dump(mode="json") for j in jobs],
        "renders": [{"id": r.id, "status": r.status, "path": r.path, "created": r.created.isoformat()} for r in renders],
    }


# ------------------------------------------------------------------ projects
class NewProject(BaseModel):
    name: str
    audience: str = ""


class ProjectPatch(BaseModel):
    name: Optional[str] = None
    audience: Optional[str] = None
    script: Optional[str] = None
    notes: Optional[str] = None
    anchor: Optional[list[float]] = None


@api.get("/projects")
def list_projects(user: User = Depends(current_user)):
    with session() as s:
        ps = s.exec(select(Project).where(Project.user_id == user.id).order_by(Project.created.desc())).all()
    return [{"id": p.id, "name": p.name, "created": p.created.isoformat(), "style_approved": p.style_approved,
             "plan_approved": p.plan_approved} for p in ps]


@api.post("/projects")
def create_project(body: NewProject, user: User = Depends(current_user)):
    p = _save(Project(user_id=user.id, name=body.name.strip() or "Untitled", audience=body.audience))
    return _project_out(p)


@api.get("/projects/{pid}")
def get_project(pid: str, user: User = Depends(current_user)):
    return _project_out(_project(pid, user))


@api.patch("/projects/{pid}")
def patch_project(pid: str, body: ProjectPatch, user: User = Depends(current_user)):
    p = _project(pid, user)
    for k in ("name", "audience", "script", "notes"):
        v = getattr(body, k)
        if v is not None:
            setattr(p, k, v)
    if body.anchor:
        p.anchor_x, p.anchor_y = body.anchor[:2]
    return _project_out(_save(p))


@api.delete("/projects/{pid}")
def delete_project(pid: str, user: User = Depends(current_user)):
    p = _project(pid, user)
    with session() as s:
        for model in (Reference, Job, Render):
            for row in s.exec(select(model).where(model.project_id == pid)).all():
                s.delete(row)
        s.delete(s.get(Project, pid)); s.commit()
    shutil.rmtree(project_dir(pid), ignore_errors=True)
    return {"ok": True}


# ------------------------------------------------------------------ step 1: references
class AddRefs(BaseModel):
    urls: list[str] = []
    channel: Optional[str] = None
    limit: int = 3


@api.post("/projects/{pid}/references")
def add_references(pid: str, body: AddRefs, user: User = Depends(current_user)):
    p = _project(pid, user)
    from app.services.youtube import is_channel
    jobs = []
    urls = [u.strip() for u in body.urls if u.strip()]
    channels = [u for u in urls if is_channel(u)] + ([body.channel] if body.channel else [])
    videos = [u for u in urls if u not in channels]
    with session() as s:
        count = len(s.exec(select(Reference).where(Reference.project_id == pid)).all())
    limit = max(1, min(body.limit, settings.max_reference_videos))
    if count + len(videos) + limit * len(channels) > settings.max_reference_videos * 2:
        raise HTTPException(400, f"Too many references. Keep it under {settings.max_reference_videos * 2} per project.")
    for u in videos:
        ref = _save(Reference(project_id=p.id, source=u, kind="youtube"))
        jobs.append(enqueue(p.id, "ingest_reference", reference_id=ref.id).id)
    for c in channels:
        jobs.append(enqueue(p.id, "resolve_channel", channel=c, limit=limit).id)
    return {"jobs": jobs, "project": _project_out(p)}


@api.post("/projects/{pid}/references/upload")
def upload_reference(pid: str, file: UploadFile = File(...), user: User = Depends(current_user)):
    p = _project(pid, user)
    ref = _save(Reference(project_id=p.id, source=file.filename or "upload", kind="upload", title=file.filename or ""))
    ref.video_path = _store_upload(p, file, f"refs/{ref.id}")
    _save(ref)
    job = enqueue(p.id, "ingest_reference", reference_id=ref.id)
    return {"jobs": [job.id], "project": _project_out(p)}


class RefPatch(BaseModel):
    include: Optional[bool] = None
    title: Optional[str] = None


@api.patch("/references/{rid}")
def patch_reference(rid: str, body: RefPatch, user: User = Depends(current_user)):
    with session() as s:
        r = s.get(Reference, rid)
    if not r:
        raise HTTPException(404)
    p = _project(r.project_id, user)
    if body.include is not None:
        r.include = body.include
    if body.title is not None:
        r.title = body.title
    _save(r)
    return _project_out(p)


@api.delete("/references/{rid}")
def delete_reference(rid: str, user: User = Depends(current_user)):
    with session() as s:
        r = s.get(Reference, rid)
        if not r:
            raise HTTPException(404)
        p = _project(r.project_id, user)
        s.delete(r); s.commit()
    shutil.rmtree(project_dir(p.id) / "refs" / rid, ignore_errors=True)
    return _project_out(p)


@api.get("/references/{rid}/sheet/{n}")
def reference_sheet(rid: str, n: int, user: User = Depends(current_user)):
    with session() as s:
        r = s.get(Reference, rid)
    if not r:
        raise HTTPException(404)
    _project(r.project_id, user)
    return FileResponse((r.sheets or [])[n]["path"])


# ------------------------------------------------------------------ step 2: style profile
class Analyze(BaseModel):
    refresh: bool = False


@api.post("/projects/{pid}/analyze")
def analyze(pid: str, body: Analyze, user: User = Depends(current_user)):
    p = _project(pid, user)
    return {"job": enqueue(p.id, "analyze", refresh=body.refresh).id}


@api.put("/projects/{pid}/style")
def put_style(pid: str, profile: StyleProfile, user: User = Depends(current_user)):
    p = _project(pid, user)
    p.style_profile, p.style_approved, p.plan_approved = profile.model_dump(), False, False
    return _project_out(_save(p))


@api.post("/projects/{pid}/style/approve")
def approve_style(pid: str, user: User = Depends(current_user)):
    p = _project(pid, user)
    if not p.style_profile:
        raise HTTPException(400, "No style profile yet")
    p.style_approved = True
    return _project_out(_save(p))


# ------------------------------------------------------------------ step 3: inputs
@api.post("/projects/{pid}/inputs")
def upload_inputs(pid: str, video: Optional[UploadFile] = File(None), audio: Optional[UploadFile] = File(None),
                  script: Optional[str] = Form(None), user: User = Depends(current_user)):
    p = _project(pid, user)
    if video:
        p.raw_video, p.words, p.plan_approved = _store_upload(p, video, "raw"), None, False
    if audio:
        p.raw_audio, p.words = _store_upload(p, audio, "raw"), None
    if script is not None:
        p.script = script
    _save(p)
    job = enqueue(p.id, "transcribe").id if (video or audio) and p.raw_video else None
    return {"job": job, "project": _project_out(p)}


@api.post("/projects/{pid}/transcribe")
def transcribe(pid: str, user: User = Depends(current_user)):
    p = _project(pid, user)
    return {"job": enqueue(p.id, "transcribe").id}


# ------------------------------------------------------------------ step 4: brief + plan
class PlanReq(BaseModel):
    feedback: str = ""


@api.post("/projects/{pid}/plan")
def make_plan(pid: str, body: PlanReq, user: User = Depends(current_user)):
    p = _project(pid, user)
    return {"job": enqueue(p.id, "plan", feedback=body.feedback).id}


@api.put("/projects/{pid}/plan")
def put_plan(pid: str, plan: EditPlan, user: User = Depends(current_user)):
    from app.services.planner import sanitize
    p = _project(pid, user)
    prof = StyleProfile(**p.style_profile) if p.style_profile else None
    p.plan, p.plan_approved = sanitize(plan, prof).model_dump(), False
    return _project_out(_save(p))


@api.post("/projects/{pid}/plan/approve")
def approve_plan(pid: str, user: User = Depends(current_user)):
    p = _project(pid, user)
    if not p.plan:
        raise HTTPException(400, "No plan yet")
    p.plan_approved = True
    return _project_out(_save(p))


class PreviewReq(BaseModel):
    times: list[float]


@api.post("/projects/{pid}/preview")
def preview(pid: str, body: PreviewReq, user: User = Depends(current_user)):
    p = _project(pid, user)
    if not p.plan or not p.raw_video:
        raise HTTPException(400, "Need a plan and raw video")
    return {"job": enqueue(p.id, "preview", times=body.times[:8]).id}


# ------------------------------------------------------------------ step 5: render
@api.post("/projects/{pid}/render")
def render(pid: str, user: User = Depends(current_user)):
    p = _project(pid, user)
    if not p.plan_approved:
        raise HTTPException(400, "Approve the edit plan first")
    return {"job": enqueue(p.id, "render").id}


# ------------------------------------------------------------------ jobs, files, catalog
@api.get("/jobs/{jid}")
def get_job(jid: str, user: User = Depends(current_user)):
    with session() as s:
        j = s.get(Job, jid)
    if not j:
        raise HTTPException(404)
    _project(j.project_id, user)
    return j.model_dump(mode="json")


@api.get("/projects/{pid}/files/{path:path}")
def get_file(pid: str, path: str, user: User = Depends(current_user)):
    p = _project(pid, user)
    root = project_dir(p.id).resolve()
    f = (root / path).resolve()
    if root not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


@api.get("/templates")
def templates():
    return template_docs()
