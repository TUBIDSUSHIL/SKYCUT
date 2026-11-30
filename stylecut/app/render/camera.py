"""Camera moves: smooth zoom in / zoom out, emphasis zooms and side shifts.

A plan's camera is a list of keyframes (t, z, mode). Between two keys with the
same mode the zoom eases (smootherstep). A mode change, or a key marked
cut=True, is a hard cut. The frame is warped with sub-pixel accuracy so slow
drifts do not jitter.
"""
from __future__ import annotations

import numpy as np

from app.schemas import CameraKey

W, H = 1920, 1080


def _ease(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (u * 6 - 15) + 10)


def camera_at(keys: list[CameraKey], t: float) -> tuple[str, float]:
    if not keys:
        return "center", 1.0
    keys = sorted(keys, key=lambda k: k.t)
    if t <= keys[0].t:
        return keys[0].mode, keys[0].z
    for a, b in zip(keys, keys[1:]):
        if a.t <= t < b.t:
            if b.cut or b.mode != a.mode:
                return a.mode, a.z
            u = (t - a.t) / max(b.t - a.t, 1e-6)
            return a.mode, a.z + (b.z - a.z) * _ease(u)
    return keys[-1].mode, keys[-1].z


def matrix(mode: str, z: float, anchor: tuple[float, float]) -> np.ndarray:
    z = max(z, 1.0)
    ax, ay = anchor
    y0 = ay - ay / z
    if mode == "shift_right":      # speaker moves right, graphics go on the left
        x0 = 0.0
    elif mode == "shift_left":     # speaker moves left
        x0 = W - W / z
    else:
        x0 = ax - ax / z
    x0 = min(max(x0, 0.0), W - W / z)
    y0 = min(max(y0, 0.0), H - H / z)
    return np.float32([[z, 0, -z * x0], [0, z, -z * y0]])
