"""Pure-math Center-of-Mass / Capture-Point / ZMP balance analyzer (Item 9).

Mirrored identically in Unity C# (Assets/_Project/Core/Scripts/Match/BalanceAnalyzer.cs)
for director transition parity, BroadcastCamera faller cut-aways, and HUD balance meters.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from koth.rules import PLATEAU_R


@dataclass(frozen=True)
class BalanceSnapshot:
    com_x: float
    com_y: float
    com_z: float
    capture_x: float
    capture_y: float
    support_margin: float  # positive = capture point inside foot support radius
    plateau_margin: float  # positive = capture point inside hill plateau
    stability_score: float  # normalized [0, 1]


def compute_balance(
    com_pos: tuple[float, float, float],
    com_vel: tuple[float, float, float],
    left_foot_xy: tuple[float, float],
    right_foot_xy: tuple[float, float],
    plateau_radius: float = PLATEAU_R,
    gravity: float = 9.81,
    foot_pad: float = 0.14,
) -> BalanceSnapshot:
    """Compute instantaneous Capture Point (LIPM) and support/plateau margins."""
    z = max(float(com_pos[2]), 0.15)
    omega0 = math.sqrt(gravity / z)
    cp_x = float(com_pos[0]) + float(com_vel[0]) / omega0
    cp_y = float(com_pos[1]) + float(com_vel[1]) / omega0

    mid_x = 0.5 * (left_foot_xy[0] + right_foot_xy[0])
    mid_y = 0.5 * (left_foot_xy[1] + right_foot_xy[1])
    half_stance = 0.5 * math.hypot(
        left_foot_xy[0] - right_foot_xy[0],
        left_foot_xy[1] - right_foot_xy[1],
    )
    support_radius = half_stance + foot_pad
    dist_to_mid = math.hypot(cp_x - mid_x, cp_y - mid_y)
    support_margin = support_radius - dist_to_mid

    cp_r = math.hypot(cp_x, cp_y)
    plateau_margin = float(plateau_radius) - cp_r

    # Smooth normalized score in [0, 1] combining stance stability and plateau margin
    stance_s = max(0.0, min(1.0, (support_margin + 0.35) / 0.70))
    plateau_s = max(0.0, min(1.0, (plateau_margin + 0.50) / 1.50))
    stability_score = 0.65 * stance_s + 0.35 * plateau_s

    return BalanceSnapshot(
        com_x=float(com_pos[0]),
        com_y=float(com_pos[1]),
        com_z=float(com_pos[2]),
        capture_x=cp_x,
        capture_y=cp_y,
        support_margin=support_margin,
        plateau_margin=plateau_margin,
        stability_score=stability_score,
    )
