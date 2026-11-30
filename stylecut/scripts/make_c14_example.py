"""Build examples/c14_plan.json: the Chris Vermeulen hook edit (v2) expressed as an EditPlan.

Usage: python scripts/make_c14_example.py path/to/words.json
"""
import json
import sys
from pathlib import Path

from app.schemas import CameraKey, EditPlan, Graphic, Tokens, Word

words = [Word(**w) for w in json.load(open(sys.argv[1]))]
K = CameraKey
camera = [
    K(t=0, z=1.00), K(t=1.55, z=1.04), K(t=1.95, z=1.14), K(t=2.45, z=1.14), K(t=3.0, z=1.02), K(t=4.879, z=1.05),
    K(t=4.88, z=1.30, mode="shift_right"), K(t=19.849, z=1.37, mode="shift_right"),
    K(t=19.85, z=1.06), K(t=24.25, z=1.06), K(t=28.5, z=1.00), K(t=28.9, z=1.14), K(t=29.6, z=1.14), K(t=30.2, z=1.03),
    K(t=32.15, z=1.06), K(t=35.35, z=1.02), K(t=35.75, z=1.12), K(t=36.549, z=1.13),
    K(t=36.55, z=1.06, cut=True), K(t=41.0, z=1.06), K(t=42.35, z=1.02), K(t=42.75, z=1.12), K(t=45.6, z=1.15),
    K(t=46.2, z=1.02), K(t=51.3, z=1.07), K(t=54.0, z=1.03), K(t=54.45, z=1.12), K(t=58.3, z=1.18),
]
def wd(text, t, accent=False):
    return {"text": text, "t": t, "accent": accent}

graphics = [
    Graphic(id="oct_chart", template="side_chart", start=4.88, end=19.85, note="L4 to L8: October numbers", params=dict(
        side="left", title="October 2026", title_at=5.05, subtitle="Same 500 stocks, two ways to hold them",
        x_labels=["Sep 30", "Oct 30"], y_min=-2, y_max=6, unit="%", axis_at=6.3,
        series=[dict(label="SPY", values=[0, -0.91], color="light", draw_at=6.4, draw_s=1.8, end_label="SPY &nbsp;-0.91%", label_at=9.6, label_pos="below"),
                dict(label="RSP", values=[0, 4.95], color="accent", draw_at=11.7, draw_s=1.8, end_label="Equal weight &nbsp;+4.95%", label_at=14.3, label_pos="above")],
        gap=dict(between=[0, 1], text="5.85-point gap", at=18.17),
        source="Source: SPY and RSP fund prices, Sep 30 to Oct 30, 2026")),
    Graphic(id="gap_card", template="kinetic_card", start=19.85, end=24.30, hide_captions=True, note="L8: biggest gap since 2009", params=dict(
        lines=[[wd("The", 20.21), wd("biggest", 20.29), wd("gap", 20.69), wd("in", 21.07), wd("favor", 21.21), wd("of", 21.59)],
               [wd("the", 21.75), wd("average", 22.04, True), wd("stock", 22.51, True), wd("since", 23.0), wd("2009.", 23.28)]],
        marker=dict({"from": 9, "to": 10, "t": 23.75}), source="Source: 24/7 Wall St, Nov 3, 2026")),
    Graphic(id="names", template="icon_tags", start=32.15, end=35.6, note="L9: the handful of names", params=dict(
        side="left", items=[dict(label="Nvidia", sub="NVDA", icon="chip", at=32.25), dict(label="Apple", sub="AAPL", icon="phone", at=32.5),
                            dict(label="Microsoft", sub="MSFT", icon="cloud", at=32.75)])),
    Graphic(id="position_card", template="kinetic_card", start=36.55, end=41.0, hide_captions=True, note="L10: one position", params=dict(
        lines=[[wd("The", 36.63), wd("S&amp;P&nbsp;500", 36.75), wd("isn't", 37.94), wd("the", 38.28), wd("market.", 38.44)],
               [wd("It's", 39.03), wd("one", 39.27), wd("position.", 39.72)]],
        marker=dict({"from": 6, "to": 7, "t": 40.2}))),
]
plan = EditPlan(duration=58.233, fps=30, anchor=(960, 420), camera=camera, graphics=graphics, words=words, tokens=Tokens(),
                brief_markdown="Hook (script L3 to L11) of 'Buy the S&P 500 and Forget It?'. Reference style: Nischa.")
plan.captions.hide_during_text_graphics = True
Path("examples").mkdir(exist_ok=True)
Path("examples/c14_plan.json").write_text(plan.model_dump_json(indent=1))
print("wrote examples/c14_plan.json")
