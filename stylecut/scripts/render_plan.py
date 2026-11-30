"""Render an EditPlan JSON locally, no server needed.

  python scripts/render_plan.py plan.json raw.mp4 out.mp4 [--audio voice.wav] [--stills 6,20,33]
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.render.pipeline import preview_stills, render  # noqa: E402
from app.schemas import EditPlan  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("plan"); ap.add_argument("video"); ap.add_argument("out")
ap.add_argument("--audio"); ap.add_argument("--work", default=".work")
ap.add_argument("--stills", help="comma-separated times: render preview stills only")
a = ap.parse_args()

plan = EditPlan(**json.load(open(a.plan)))
if a.stills:
    for p in preview_stills(plan, Path(a.video), Path(a.work) / "stills", [float(x) for x in a.stills.split(",")]):
        print(p)
    sys.exit()
t0 = time.time()
render(plan, Path(a.video), Path(a.out), Path(a.work), Path(a.audio) if a.audio else None,
       progress=lambda s, p: print(f"\r{s:9s} {p*100:5.1f}%", end="", flush=True))
print(f"\nwrote {a.out} in {time.time()-t0:.0f}s")
