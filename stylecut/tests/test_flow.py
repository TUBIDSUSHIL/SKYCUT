"""End-to-end flow with the fake model: references -> style -> inputs -> plan -> render.

Run: pytest -q   (needs ffmpeg and Playwright Chromium; no API key)
"""
import os
import subprocess
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ.update(DATA_DIR=str(TMP / "data"), LLM_PROVIDER="fake", REDIS_URL="", SECRET_KEY="test")

from fastapi.testclient import TestClient  # noqa: E402

import app.services.transcribe as tr  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import Word  # noqa: E402

CLIP = TMP / "clip.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=8",
                "-f", "lavfi", "-i", "sine=frequency=220:duration=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(CLIP)], check=True)
WORDS = [Word(w=w, s=0.3 + i * 0.6, e=0.7 + i * 0.6) for i, w in enumerate("This is a short test of the whole pipeline today.".split())]
tr.transcribe_words = lambda media: WORDS  # no whisper download in tests


def wait(c, job_id, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = c.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("done", "error"):
            assert j["status"] == "done", j["error"]
            return j
        time.sleep(0.5)
    raise TimeoutError(job_id)


def test_full_flow():
    with TestClient(app) as c:
        assert c.post("/api/auth/register", json={"email": "a@b.co", "password": "password123"}).status_code == 200
        p = c.post("/api/projects", json={"name": "Demo", "audience": "50+ investors"}).json()
        pid = p["id"]
        with CLIP.open("rb") as f:
            r = c.post(f"/api/projects/{pid}/references/upload", files={"file": ("ref.mp4", f, "video/mp4")}).json()
        wait(c, r["jobs"][0])
        proj = c.get(f"/api/projects/{pid}").json()
        assert proj["references"][0]["status"] == "ready" and proj["references"][0]["sheets"]

        wait(c, c.post(f"/api/projects/{pid}/analyze", json={}).json()["job"])
        proj = c.get(f"/api/projects/{pid}").json()
        assert proj["style_profile"]["elements"]
        assert c.post(f"/api/projects/{pid}/plan", json={}).status_code == 200  # job will fail: style not approved
        assert c.post(f"/api/projects/{pid}/style/approve").json()["style_approved"]

        with CLIP.open("rb") as f:
            r = c.post(f"/api/projects/{pid}/inputs", files={"video": ("raw.mp4", f, "video/mp4")}, data={"script": "This is a test."}).json()
        wait(c, r["job"])
        wait(c, c.post(f"/api/projects/{pid}/plan", json={}).json()["job"])
        proj = c.get(f"/api/projects/{pid}").json()
        plan = proj["plan"]
        assert plan["graphics"] and plan["camera"]

        plan["graphics"][0]["params"]["source"] = "Edited by the user"   # user edit round-trip
        assert c.put(f"/api/projects/{pid}/plan", json=plan).status_code == 200
        assert c.post(f"/api/projects/{pid}/render").status_code == 400     # not approved yet
        c.post(f"/api/projects/{pid}/plan/approve")

        prev = wait(c, c.post(f"/api/projects/{pid}/preview", json={"times": [3.0]}).json()["job"])
        assert c.get(f"/api/projects/{pid}/files/{prev['result']['stills'][0]}").status_code == 200

        done = wait(c, c.post(f"/api/projects/{pid}/render").json()["job"])
        video = c.get(f"/api/projects/{pid}/files/{done['result']['path']}")
        assert video.status_code == 200 and len(video.content) > 10000

        c.post("/api/auth/logout")
        assert c.get(f"/api/projects/{pid}").status_code == 401
