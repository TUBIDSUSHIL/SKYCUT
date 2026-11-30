"""Render graphic templates to PNG frame sequences with a headless browser.

Each template in ./templates is an HTML fragment that defines build() and
render(T). The page gets three globals: P (the graphic's params), TK (style
tokens) and T0/T1 (the graphic's start and end on the timeline). Adding a new
template = adding one HTML file and its id to schemas.TEMPLATE_IDS.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Optional

from app.schemas import Graphic, Tokens

TEMPLATES = Path(__file__).parent / "templates"
OPAQUE = {"kinetic_card"}


def page_html(g: Graphic, tokens: Tokens) -> str:
    base = (TEMPLATES / "_base.html").read_text(encoding="utf-8")
    body = (TEMPLATES / f"{g.template}.html").read_text(encoding="utf-8")
    params = (f"<script>const P={json.dumps(g.params)};const TK={tokens.model_dump_json()};"
              f"const T0={g.start};const T1={g.end};</script>")
    return base.replace("<!--PARAMS-->", params).replace("<!--TEMPLATE-->", body)


def render_graphics(graphics: list[Graphic], tokens: Tokens, out_dir: Path, fps: int = 30,
                    progress: Optional[Callable[[float], None]] = None, still_at: Optional[float] = None) -> dict[str, Path]:
    """Render every graphic to out_dir/<id>/00000.png ...; returns id -> folder.
    With still_at set, renders a single frame per graphic (for previews)."""
    from playwright.sync_api import sync_playwright

    out: dict[str, Path] = {}
    total = sum(max(1, round((g.end - g.start) * fps)) for g in graphics) or 1
    done = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for g in graphics:
            page = browser.new_page(viewport={"width": 1920, "height": 1080})
            page.set_content(page_html(g, tokens))
            page.wait_for_timeout(250)
            d = out_dir / g.id
            d.mkdir(parents=True, exist_ok=True)
            transparent = g.template not in OPAQUE
            if still_at is not None:
                page.evaluate(f"render({min(max(still_at, g.start), g.end - 0.01)})")
                page.screenshot(path=str(d / "still.png"), omit_background=transparent)
            else:
                n = max(1, round((g.end - g.start) * fps))
                for i in range(n):
                    page.evaluate(f"render({g.start + i / fps})")
                    page.screenshot(path=str(d / f"{i:05d}.png"), omit_background=transparent)
                    done += 1
                    if progress and done % 15 == 0:
                        progress(done / total)
            page.close()
            out[g.id] = d
        browser.close()
    return out
