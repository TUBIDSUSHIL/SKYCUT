"""Colour grade as an ffmpeg filter chain, driven by the plan's Grade settings."""
from app.schemas import Grade


def grade_filter(g: Grade) -> str:
    h = g.highlights
    p80 = 0.8 - (1 - h) * 0.5
    mid = 0.5 - (1 - g.contrast) * 0.1
    parts = [f"curves=master='0/{g.shadows:.3f} 0.25/0.25 0.5/{mid:.3f} 0.8/{p80:.3f} 1/{h:.3f}'"]
    if abs(g.contrast - 1) > 1e-3:
        parts.append(f"eq=contrast={g.contrast:.3f}")
    if abs(g.saturation - 1) > 1e-3:
        parts.append(f"eq=saturation={g.saturation:.3f}")
    w = g.warmth
    if abs(w) > 1e-4:
        parts.append(f"colorbalance=rm={w:.3f}:bm={-w:.3f}:rh={w*0.6:.3f}:bh={-w*0.8:.3f}")
    parts.append("format=yuv420p")
    return ",".join(parts)
