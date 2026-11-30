"""Database tables (SQLModel). SQLite by default, Postgres via DATABASE_URL."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column
from sqlalchemy.types import JSON
from sqlmodel import Field, Session, SQLModel, create_engine

from app.config import settings


def _id() -> str:
    return uuid.uuid4().hex[:12]


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    email: str = Field(index=True, unique=True)
    pw_hash: str
    created: datetime = Field(default_factory=_now)


class Project(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    name: str
    audience: str = ""
    created: datetime = Field(default_factory=_now)
    # step 2
    style_profile: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    style_approved: bool = False
    # step 3
    raw_video: Optional[str] = None
    raw_audio: Optional[str] = None
    script: str = ""
    notes: str = ""
    duration: float = 0
    anchor_x: float = 960
    anchor_y: float = 420
    words: Optional[list[dict[str, Any]]] = Field(default=None, sa_column=Column(JSON))
    # step 4
    plan: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    plan_approved: bool = False


class Reference(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    project_id: str = Field(index=True)
    source: str                      # url or uploaded file name
    kind: str = "youtube"            # youtube | upload
    title: str = ""
    status: str = "queued"           # queued | downloading | sampling | ready | analysed | error
    error: str = ""
    include: bool = True             # user can exclude a reference from the profile
    video_path: Optional[str] = None
    captions_path: Optional[str] = None
    sheets: Optional[list[dict[str, Any]]] = Field(default=None, sa_column=Column(JSON))
    notes: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    created: datetime = Field(default_factory=_now)


class Job(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    project_id: str = Field(index=True)
    kind: str
    status: str = "queued"           # queued | running | done | error
    stage: str = ""
    progress: float = 0
    error: str = ""
    args: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    result: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    created: datetime = Field(default_factory=_now)
    updated: datetime = Field(default_factory=_now)


class Render(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    project_id: str = Field(index=True)
    job_id: str
    status: str = "queued"
    path: Optional[str] = None
    plan_snapshot: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    created: datetime = Field(default_factory=_now)


engine = create_engine(settings.db_url, connect_args={"check_same_thread": False} if settings.db_url.startswith("sqlite") else {})


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


def session() -> Session:
    return Session(engine, expire_on_commit=False)


def project_dir(project_id: str):
    d = settings.data_dir / "projects" / project_id
    d.mkdir(parents=True, exist_ok=True)
    return d
