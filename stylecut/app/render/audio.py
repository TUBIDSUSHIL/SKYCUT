"""Voice clean-up: hum notches, noise reduction, gate, tone, de-ess, then linear gain to target loudness.

Loudness is set with a measured linear gain (not dynamic loudnorm) so the
pauses between words are not pumped up with room noise.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from app.schemas import AudioSettings


def _chain(a: AudioSettings) -> str:
    f = [f"highpass=f={a.highpass_hz}:p=2"]
    f += [f"bandreject=f={hz}:w=10:width_type=h" for hz in a.hum_notch_hz]
    if a.denoise > 0:
        f.append(f"afftdn=nr={a.denoise:g}:nf=-46")
    if a.gate:
        f.append("agate=threshold=0.015:ratio=4:range=0.15:attack=5:release=200")
    if a.mud_cut_db:
        f.append(f"equalizer=f=250:t=q:w=1.0:g={a.mud_cut_db:g}")
    if a.presence_db:
        f.append(f"equalizer=f=3500:t=q:w=0.9:g={a.presence_db:g}")
        f.append("highshelf=f=6500:g=3")
    if a.deess:
        f.append("deesser=i=0.4")
    f.append("acompressor=threshold=-20dB:ratio=2:attack=10:release=150")
    return ",".join(f)


def measure_lufs(path: Path) -> float:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", out)
    return float(m[-1]) if m else -23.0


def process_audio(src: Path, out: Path, a: AudioSettings, duration: float | None = None) -> Path:
    tmp = out.with_suffix(".stage1.wav")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-af", _chain(a), "-ar", "48000", "-ac", "2"]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    subprocess.run(cmd + ["-c:a", "pcm_s16le", str(tmp)], check=True)
    gain = a.target_lufs - measure_lufs(tmp)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af",
                    f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false", "-c:a", "pcm_s16le", str(out)], check=True)
    tmp.unlink(missing_ok=True)
    return out
