"""Background jobs. With REDIS_URL set, jobs go to an RQ worker; otherwise they run in a local thread (dev)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app.config import settings
from app.db import Job, session

_pool = ThreadPoolExecutor(max_workers=2)


def enqueue(project_id: str, kind: str, **args) -> Job:
    job = Job(project_id=project_id, kind=kind, args=args)
    with session() as s:
        s.add(job); s.commit(); s.refresh(job)
    if settings.redis_url:
        from redis import Redis
        from rq import Queue
        Queue("stylecut", connection=Redis.from_url(settings.redis_url), default_timeout=60 * 60 * 3).enqueue(
            "app.tasks.run_job", job.id, job_id=f"sc-{job.id}")
    else:
        from app.tasks import run_job
        _pool.submit(run_job, job.id)
    return job


def update(job_id: str, **fields) -> None:
    with session() as s:
        job = s.get(Job, job_id)
        if not job:
            return
        for k, v in fields.items():
            setattr(job, k, v)
        job.updated = datetime.now(timezone.utc)
        s.add(job); s.commit()


def progress_cb(job_id: str):
    last = {"p": -1.0, "stage": ""}

    def cb(stage: str, p: float) -> None:
        if stage != last["stage"] or p - last["p"] >= 0.02 or p >= 1:
            last.update(p=p, stage=stage)
            update(job_id, stage=stage, progress=round(p, 3))
    return cb
