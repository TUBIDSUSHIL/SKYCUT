"""Word-timed captions written as an ASS subtitle file.

text_only = white words with a thin outline, no box (the default).
boxed     = words on an opaque box.
"""
from __future__ import annotations

from app.schemas import CaptionStyle, EditPlan, Word


def _hex_to_ass(hex_color: str, alpha: int = 0) -> str:
    h = hex_color.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def hidden_ranges(plan: EditPlan) -> list[tuple[float, float]]:
    return [(g.start, g.end) for g in plan.graphics if g.hide_captions]


def chunk_words(words: list[Word], c: CaptionStyle, hide: list[tuple[float, float]]) -> list[list[Word]]:
    def hidden(t: float) -> bool:
        return any(a - 0.05 <= t < b - 0.06 for a, b in hide)

    chunks, cur = [], []
    for w in words:
        if hidden(w.s):
            if cur:
                chunks.append(cur); cur = []
            continue
        if cur:
            gap = w.s - cur[-1].e
            text = " ".join(x.w for x in cur + [w])
            if len(cur) >= c.max_words or len(text) > c.max_chars or gap > 0.35 or cur[-1].w[-1:] in ".,?!”":
                chunks.append(cur); cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    merged: list[list[Word]] = []
    for ch in chunks:  # fold one-word orphans into the chunk before
        if merged and len(ch) == 1 and ch[0].s - merged[-1][-1].e < 0.35 and \
                len(" ".join(x.w for x in merged[-1] + ch)) <= c.max_chars + 6:
            merged[-1] = merged[-1] + ch
        else:
            merged.append(ch)
    return merged


def _ts(t: float) -> str:
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def write_ass(plan: EditPlan, path) -> int:
    c = plan.captions
    hide = hidden_ranges(plan) if c.hide_during_text_graphics else []
    chunks = chunk_words(plan.words, c, hide) if c.enabled and c.style != "none" else []
    border_style, outline, back = (3, 18, _hex_to_ass("#000000", 0x40)) if c.style == "boxed" else (1, c.outline, _hex_to_ass("#000000", 0x96))
    events = []
    for i, ch in enumerate(chunks):
        start = ch[0].s
        nxt = chunks[i + 1][0].s if i + 1 < len(chunks) else plan.duration
        end = min(nxt, ch[-1].e + 0.6)
        for a, b in hide:
            if start < a < end:
                end = a
        end = max(end, start + 0.45)
        text = " ".join(x.w for x in ch).replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Cap,,0,0,0,,{text}")
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{c.font},{c.size},{_hex_to_ass(c.color)},{_hex_to_ass(c.color)},{_hex_to_ass('#000000', 0x70)},{back},-1,0,0,0,100,100,0,0,{border_style},{outline},2,2,80,80,{c.margin_bottom},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(events) + "\n"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(ass)
    return len(events)
