"""Canned model answers used when LLM_PROVIDER=fake (tests, demos without an API key)."""
from __future__ import annotations

import re


def answer(task: str, system: str, texts: list[str]) -> dict:
    if task == "reference_notes":
        return {"talking_head": {"framing": "medium centred", "zoom": "smooth push-ins", "side_shift": True, "dimming": True, "notes": ""},
                "captions": {"present": False, "style": "none", "position": "", "notes": ""},
                "palette": {"canvas": "#FFFFFF", "panel": "#FDF0DF", "ink": "#111111", "accent": "#F5A623", "notes": ""},
                "typography": {"headline": "Poppins Bold", "body": "Poppins", "notes": ""},
                "elements": [{"kind": "kinetic_card", "name": "Text card", "description": "cream card, words build", "t": [12.0], "how_it_animates": "word by word"}],
                "b_roll": "rare", "transitions": "hard cuts", "pacing": {"graphic_every_s": 20, "notes": ""}, "summary": "Clean explainer style."}
    if task == "style_profile":
        ref = re.search(r'"reference_id": "([^"]+)"', " ".join(texts))
        rid = ref.group(1) if ref else "ref"
        return {"name": "Fake style", "summary": "Calm talking head with bright explainer graphics.",
                "elements": [{"template": "kinetic_card", "name": "Text card", "description": "Cream card, words build in sync.",
                              "when_to_use": "Key one-line ideas", "references": [{"reference_id": rid, "t": 12.0, "note": ""}]},
                             {"template": "big_number", "name": "Big number", "description": "Number counts up beside speaker.",
                              "when_to_use": "A single statistic", "references": []}]}
    if task == "edit_plan":
        words = [l.split("|") for l in next((t for t in texts if t.startswith("Transcript")), "").splitlines()[1:]]
        words = [(float(w[1]), float(w[2]), w[3]) for w in words if len(w) == 4]
        if not words:
            return {"camera": [], "graphics": [], "brief_markdown": "", "flags": ["No transcript"]}
        a = words[min(2, len(words) - 1)][0]
        card = [{"text": w, "t": s} for s, e, w in words[3:8]]
        b = card[0]["t"] if card else a + 1
        return {"camera": [],
                "graphics": [{"id": "card1", "template": "kinetic_card", "start": b - 0.1, "end": b + 4.5,
                              "params": {"lines": [card]}, "hide_captions": True, "note": "demo"}],
                "brief_markdown": "| Time | Line | What happens | On screen |\n|---|---|---|---|\n| 0:00 | Intro | Text card | Key line |",
                "flags": ["Demo plan from the fake model"]}
    return {}
