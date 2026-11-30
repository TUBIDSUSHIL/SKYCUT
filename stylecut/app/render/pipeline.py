"""Full render: raw footage + EditPlan -> finished MP4.

Stages (each reports progress):
  1. audio    clean voice, set loudness
  2. graphics template frames
  3. camera   normalise to 1920x1080, smooth zooms / shifts, colour grade
  4. compose  overlays + captions + audio -> H.264 MP4
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Optional

import cv2
import numpy as np

from app.render import audio as audio_mod
from app.render.camera import H, W, camera_at, matrix
from app.render.captions import write_ass
from app.render.grade import grade_filter
from app.render.graphics import render_graphics
from app.schemas import EditPlan

FONTS_DIR = "/usr/share/fonts"


def probe_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def _camera_pass(plan: EditPlan, video: Path, out: Path, progress: Callable[[float], None]) -> None:
    n = round(plan.duration * plan.fps)
    norm = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={plan.fps}"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-vf", norm, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(plan.fps), "-i", "-", "-vf", grade_filter(plan.grade),
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", str(out)], stdin=subprocess.PIPE)
    last = None
    for i in range(n):
        buf = dec.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            if last is None:
                break
            frame = last                     # hold the last frame if the video is a little short
        else:
            frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            last = frame
        mode, z = camera_at(plan.camera, i / plan.fps)
        if z > 1.0005 or mode != "center":
            frame = cv2.warpAffine(frame, matrix(mode, z, plan.anchor), (W, H), flags=cv2.INTER_CUBIC,
                                   borderMode=cv2.BORDER_REFLECT)
        enc.stdin.write(frame.tobytes())
        if i % 30 == 0:
            progress(i / n)
    enc.stdin.close(); enc.wait()
    dec.stdout.close(); dec.terminate(); dec.wait()


def render(plan: EditPlan, video: Path, out: Path, work: Path, audio: Optional[Path] = None,
           progress: Optional[Callable[[str, float], None]] = None) -> Path:
    progress = progress or (lambda stage, p: None)
    work.mkdir(parents=True, exist_ok=True)

    progress("audio", 0.0)
    clean = audio_mod.process_audio(audio or video, work / "voice.wav", plan.audio, plan.duration)
    progress("audio", 1.0)

    gfx_dirs = render_graphics(plan.graphics, plan.tokens, work / "gfx", plan.fps,
                               progress=lambda p: progress("graphics", p))
    progress("graphics", 1.0)

    base = work / "base.mp4"
    _camera_pass(plan, video, base, lambda p: progress("camera", p))
    progress("camera", 1.0)

    progress("compose", 0.0)
    ass = work / "captions.ass"
    write_ass(plan, ass)
    inputs = ["-i", str(base), "-i", str(clean)]
    parts = ["[0:v]format=yuv420p,setsar=1[v0]"]
    prev = "v0"
    for k, g in enumerate(plan.graphics, start=2):
        inputs += ["-framerate", str(plan.fps), "-i", str(gfx_dirs[g.id] / "%05d.png")]
        parts.append(f"[{k}:v]format=rgba,setpts=PTS-STARTPTS+{g.start}/TB[o{k}]")
        parts.append(f"[{prev}][o{k}]overlay=eof_action=pass:format=auto[v{k}]")
        prev = f"v{k}"
    ass_path = str(ass).replace(":", r"\:")
    parts.append(f"[{prev}]ass={ass_path}:fontsdir={FONTS_DIR},format=yuv420p[out]")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex", ";".join(parts),
                    "-map", "[out]", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{plan.duration:.3f}", str(out)],
                   check=True)
    progress("compose", 1.0)
    return out


def preview_stills(plan: EditPlan, video: Path, work: Path, times: list[float]) -> list[Path]:
    """Fast look at chosen moments without a full render: camera + grade + graphic + captions off."""
    work.mkdir(parents=True, exist_ok=True)
    outs = []
    for t in times:
        raw = work / f"raw_{t:.2f}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", str(raw)], check=True)
        frame = cv2.imread(str(raw))
        mode, z = camera_at(plan.camera, t)
        frame = cv2.warpAffine(frame, matrix(mode, z, plan.anchor), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        cv2.imwrite(str(raw), frame)
        active = [g for g in plan.graphics if g.start <= t < g.end]
        graded = work / f"still_{t:.2f}.png"
        chain = grade_filter(plan.grade)
        if active:
            gdirs = render_graphics(active, plan.tokens, work / f"gfx_{t:.2f}", plan.fps, still_at=t)
            ins, fc, prev = ["-i", str(raw)], [f"[0:v]{chain}[b]"], "b"
            for k, g in enumerate(active, start=1):
                ins += ["-i", str(gdirs[g.id] / "still.png")]
                fc.append(f"[{prev}][{k}:v]overlay[o{k}]"); prev = f"o{k}"
            subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", f"[{prev}]", str(graded)], check=True)
        else:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", chain, str(graded)], check=True)
        outs.append(graded)
    return outs
