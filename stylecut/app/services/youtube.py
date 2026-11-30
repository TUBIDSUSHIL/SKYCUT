"""Find and download reference videos with yt-dlp.

Only analyse videos you have the right to use for reference; respect YouTube's
Terms of Service and the creator's rights. Downloads are kept at 720p or
lower and are only used to sample frames and read captions.
"""
from __future__ import annotations

import re
from pathlib import Path


def normalise_channel(text: str) -> str:
    text = text.strip()
    if text.startswith("http"):
        url = text.rstrip("/")
        return url if re.search(r"/(videos|streams|shorts)$", url) else url + "/videos"
    handle = text if text.startswith("@") else "@" + text.replace(" ", "")
    return f"https://www.youtube.com/{handle}/videos"


def is_channel(text: str) -> bool:
    t = text.strip()
    return t.startswith("@") or bool(re.search(r"youtube\.com/(@|channel/|c/|user/)", t)) and "watch?v=" not in t


def list_channel(text: str, limit: int) -> list[dict]:
    """Latest uploads from a channel: [{url, title, duration}]."""
    import yt_dlp
    opts = {"quiet": True, "extract_flat": "in_playlist", "playlistend": max(limit * 3, limit), "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(normalise_channel(text), download=False)
    out = []
    for e in info.get("entries") or []:
        url = e.get("url") or ""
        if not url.startswith("http"):
            url = f"https://www.youtube.com/watch?v={e.get('id')}"
        if "/shorts/" in url:
            continue
        out.append({"url": url, "title": e.get("title") or "", "duration": e.get("duration")})
        if len(out) >= limit:
            break
    return out


def download(url: str, dest: Path, max_minutes: float = 25) -> dict:
    """Download one video (<=720p) plus English captions if available."""
    import yt_dlp
    dest.mkdir(parents=True, exist_ok=True)
    opts = {
        "quiet": True,
        "outtmpl": str(dest / "source.%(ext)s"),
        "format": "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/b[height<=720]/b",
        "merge_output_format": "mp4",
        "writesubtitles": True, "writeautomaticsub": True, "subtitleslangs": ["en", "en-US", "en-GB"],
        "subtitlesformat": "vtt",
        "match_filter": yt_dlp.utils.match_filter_func(f"duration < {int(max_minutes * 60)}"),
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    video = next((p for p in dest.glob("source.*") if p.suffix in (".mp4", ".mkv", ".webm")), None)
    if not video:
        raise RuntimeError("Download failed or the video is longer than the limit")
    vtt = next(iter(sorted(dest.glob("source*.vtt"))), None)
    return {"video": str(video), "captions": str(vtt) if vtt else None, "title": info.get("title", ""),
            "channel": info.get("channel") or info.get("uploader", ""), "duration": info.get("duration")}
