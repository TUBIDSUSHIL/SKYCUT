"""Sample frames from a reference video and pack them into labelled contact sheets.

Frames come from two sources: one every N seconds (coverage) and one at every
scene change (so short graphics are not missed). Sheets are 3x3 grids with the
timestamp burned into each tile so the model can cite exact moments.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _font(size: int):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def scene_times(video: Path, threshold: float = 0.3) -> list[float]:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{threshold})',showinfo",
                          "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", out)]


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def sample(video: Path, dest: Path, every_s: float = 4.0, max_frames: int = 180) -> list[tuple[float, Path]]:
    dest.mkdir(parents=True, exist_ok=True)
    dur = duration(video)
    times = [round(t, 2) for t in frange(0.5, dur, every_s)]
    for t in scene_times(video):
        if all(abs(t + 0.4 - x) > 1.0 for x in times):
            times.append(round(t + 0.4, 2))           # just after the cut, once the graphic has built
    times = sorted(t for t in times if t < dur - 0.2)
    if len(times) > max_frames:                        # thin evenly, keep scene frames' spread
        step = len(times) / max_frames
        times = [times[int(i * step)] for i in range(max_frames)]
    frames = []
    for t in times:
        p = dest / f"f_{t:08.2f}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=640:-2", "-q:v", "3", str(p)], check=False)
        if p.exists():
            frames.append((t, p))
    return frames


def frange(a: float, b: float, step: float):
    t = a
    while t < b:
        yield t
        t += step


def contact_sheets(frames: list[tuple[float, Path]], dest: Path, cols: int = 3, rows: int = 3) -> list[dict]:
    dest.mkdir(parents=True, exist_ok=True)
    per = cols * rows
    sheets, font = [], _font(26)
    for n in range(0, len(frames), per):
        batch = frames[n:n + per]
        tw, th = 640, 360
        sheet = Image.new("RGB", (cols * tw, rows * th), "black")
        d = ImageDraw.Draw(sheet)
        for i, (t, p) in enumerate(batch):
            im = Image.open(p).convert("RGB").resize((tw, th))
            x, y = (i % cols) * tw, (i // cols) * th
            sheet.paste(im, (x, y))
            label = f"{int(t // 60)}:{t % 60:04.1f}"
            d.rectangle([x, y, x + 120, y + 38], fill="black")
            d.text((x + 8, y + 5), label, fill="yellow", font=font)
        path = dest / f"sheet_{n // per:03d}.jpg"
        sheet.save(path, quality=85)
        sheets.append({"path": str(path), "times": [t for t, _ in batch]})
    return sheets
