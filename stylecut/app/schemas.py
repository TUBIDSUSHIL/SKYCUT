"""Data contracts shared by the analyser, the planner, the API and the renderer.

Everything the user can review and edit is one of these models, stored as JSON:
  StyleProfile  what the reference videos look like (step 2, editable)
  EditPlan      what will happen to the raw footage, second by second (step 4, editable)
"""
from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

TEMPLATE_IDS = Literal[
    "kinetic_card",   # full-screen card, words build in sync with speech
    "side_chart",     # line/slope chart on a dimmed side while the speaker keeps talking
    "icon_tags",      # stacked name tags with icons beside the speaker
    "text_over",      # one short phrase over the footage, no box
    "big_number",     # one number that counts up beside the speaker
    "agenda_list",    # vertical list that builds item by item over a dimmed frame
    "link_pill",      # outlined pill CTA plus "link in the description"
]
TEMPLATE_LIST = list(TEMPLATE_IDS.__args__)  # type: ignore[attr-defined]
ICONS = ["chip", "phone", "cloud", "chart", "bank", "dollar", "globe", "oil", "gold", "house", "shield", "clock", "user", "check"]


# ---------------------------------------------------------------- style profile
class Tokens(BaseModel):
    canvas: str = "#FFFFFF"
    panel: str = "#FDF0DF"
    ink: str = "#111111"
    accent: str = "#F5A623"
    muted: str = "#8A8A8A"
    negative: str = "#E25C4B"
    font_headline: str = "Poppins"
    font_body: str = "Poppins"


class TalkingHead(BaseModel):
    framing: str = "Medium shot, centred, soft background"
    zoom_style: Literal["smooth", "cut"] = "smooth"
    drift: bool = True                      # slow push in / pull out on plain talking head
    drift_amount: float = 0.05              # 1.00 -> 1.05
    emphasis_zoom: float = 1.14             # zoom on key lines
    emphasis_every_s: float = 12.0
    side_shift_for_graphics: bool = True
    dim_opacity: float = 0.7


class CaptionStyle(BaseModel):
    enabled: bool = True
    style: Literal["text_only", "boxed", "none"] = "text_only"
    font: str = "Poppins"
    size: int = 64
    color: str = "#FFFFFF"
    outline: int = 3
    max_words: int = 5
    max_chars: int = 28
    margin_bottom: int = 72
    hide_during_text_graphics: bool = True


class Grade(BaseModel):
    contrast: float = Field(1.0, description="1 = unchanged, lower = flatter")
    highlights: float = Field(0.92, description="top of the curve, 1 = unchanged")
    shadows: float = Field(0.035, description="black lift, 0 = unchanged")
    saturation: float = 1.06
    warmth: float = Field(0.025, description="+ warmer, - cooler")


class AudioSettings(BaseModel):
    target_lufs: float = -14.0
    highpass_hz: int = 85
    hum_notch_hz: list[int] = [120, 180]
    denoise: float = Field(30, description="afftdn noise reduction in dB, 0 = off")
    gate: bool = True
    mud_cut_db: float = -4
    presence_db: float = 6
    deess: bool = True


class ReferenceMark(BaseModel):
    reference_id: str
    t: float
    note: str = ""


class StyleElement(BaseModel):
    template: TEMPLATE_IDS
    name: str
    description: str
    when_to_use: str
    references: list[ReferenceMark] = []
    defaults: dict[str, Any] = {}


class StyleProfile(BaseModel):
    name: str = "Untitled style"
    summary: str = ""
    tokens: Tokens = Tokens()
    talking_head: TalkingHead = TalkingHead()
    captions: CaptionStyle = CaptionStyle()
    grade: Grade = Grade()
    audio: AudioSettings = AudioSettings()
    pacing_graphic_every_s: float = 20.0
    min_hold_s: float = 4.0
    elements: list[StyleElement] = []
    audience_notes: list[str] = []
    notes: list[str] = []


# ---------------------------------------------------------------- edit plan
class Word(BaseModel):
    w: str
    s: float
    e: float


class CameraKey(BaseModel):
    t: float
    z: float = 1.0
    mode: Literal["center", "shift_right", "shift_left"] = "center"
    cut: bool = False  # hard cut into this key (mode changes always cut)


class Graphic(BaseModel):
    id: str
    template: TEMPLATE_IDS
    start: float
    end: float
    params: dict[str, Any] = {}
    hide_captions: bool = False
    note: str = ""


class EditPlan(BaseModel):
    duration: float
    fps: int = 30
    anchor: tuple[float, float] = (960, 420)   # face position in the source frame (px)
    camera: list[CameraKey] = []
    graphics: list[Graphic] = []
    captions: CaptionStyle = CaptionStyle()
    grade: Grade = Grade()
    audio: AudioSettings = AudioSettings()
    tokens: Tokens = Tokens()
    words: list[Word] = []
    brief_markdown: str = ""
    flags: list[str] = []
