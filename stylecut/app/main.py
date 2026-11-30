"""StyleCut web server: landing page at /, the app at /app, the API at /api."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import init_db
from app.routes.api import api

WEB = Path(__file__).resolve().parents[1] / "web"

@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="StyleCut", version="0.1.0", lifespan=lifespan)
app.include_router(api)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/", include_in_schema=False)
def landing():
    return FileResponse(WEB / "landing" / "index.html")


@app.get("/app", include_in_schema=False)
@app.get("/app/{rest:path}", include_in_schema=False)
def spa(rest: str = ""):
    return FileResponse(WEB / "app" / "index.html")


@app.get("/healthz", include_in_schema=False)
def health():
    return {"ok": True}
