"""The template catalog the models choose from, read straight from each template's header comment."""
import re
from pathlib import Path

from app.schemas import ICONS, TEMPLATE_LIST

TEMPLATES = Path(__file__).resolve().parents[1] / "render" / "templates"


def template_docs() -> dict[str, str]:
    docs = {}
    for tid in TEMPLATE_LIST:
        html = (TEMPLATES / f"{tid}.html").read_text(encoding="utf-8")
        m = re.search(r"<!--(.*?)-->", html, re.S)
        docs[tid] = (m.group(1).strip() if m else tid)
    return docs


def catalog_text() -> str:
    lines = [f"### {tid}\n{doc}" for tid, doc in template_docs().items()]
    return "\n\n".join(lines) + f"\n\nAllowed icons: {', '.join(ICONS)}"
