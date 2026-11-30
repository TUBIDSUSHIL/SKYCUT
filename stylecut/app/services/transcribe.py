"""Transcripts: word timings for the raw footage, rough text for references."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from app.config import settings
from app.schemas import Word

_model = None


def transcribe_words(media: Path) -> list[Word]:
    """Word-level timings with faster-whisper (runs on CPU; the model downloads once)."""
    global _model
    if os.getenv("TRANSCRIBE_PROVIDER") == "fake":       # demos/tests without the Whisper download
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1",
                                    str(media)], capture_output=True, text=True).stdout or 0)
        demo = "this is a demo transcript used without whisper so the rest of the pipeline can run".split()
        return [Word(w=demo[i % len(demo)], s=round(0.3 + i * 0.5, 2), e=round(0.7 + i * 0.5, 2)) for i in range(int((dur - 0.5) / 0.5))]
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
    wav = media.with_suffix(".16k.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(media), "-ac", "1", "-ar", "16000", str(wav)], check=True)
    segments, _ = _model.transcribe(str(wav), word_timestamps=True, beam_size=5)
    words = [Word(w=w.word.strip(), s=round(w.start, 2), e=round(w.end, 2)) for s in segments for w in (s.words or [])]
    wav.unlink(missing_ok=True)
    return [w for w in words if w.w]


def vtt_text(path: Path, max_chars: int = 12000) -> str:
    """Plain timestamped text from a .vtt file (YouTube auto-captions repeat lines; dedupe them)."""
    lines, last = [], ""
    stamp = None
    for raw in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        m = re.match(r"(\d+):(\d+):([\d.]+) -->", raw)
        if m:
            stamp = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]); continue
        text = re.sub(r"<[^>]+>", "", raw).strip()
        if not text or text == last or raw.startswith(("WEBVTT", "Kind:", "Language:")):
            continue
        last = text
        lines.append(f"[{int(stamp // 60)}:{stamp % 60:04.1f}] {text}" if stamp is not None else text)
    out = "\n".join(lines)
    return out[:max_chars]
