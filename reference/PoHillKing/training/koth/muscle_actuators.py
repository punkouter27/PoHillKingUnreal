"""Opt-in Hill-type muscle-tendon actuator model and short-term metabolic fatigue tracker.

Default MJCF generation in koth/build_mjcf.py remains PD servos so shipped brains stay valid.
Passing an MJCF root to apply_muscle_actuators() converts position servos into MuJoCo
Hill-type <muscle> actuators or augments torque limits with physiological force-velocity
and fatigue curves.
"""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import numpy as np

CONFIG_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "config", "muscle_actuators.json"))


@dataclass(frozen=True)
class MuscleConfig:
    timeconst_act: float = 0.015
    timeconst_deact: float = 0.045
    lmin: float = 0.5
    lmax: float = 1.6
    vmax: float = 1.5
    fpmax: float = 1.3
    fvmax: float = 1.2
    fatigue_rate: float = 0.08
    recovery_rate: float = 0.12
    min_torque_scale: float = 0.45


def load_muscle_config(path: str = CONFIG_PATH) -> MuscleConfig:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return MuscleConfig(
        timeconst_act=float(raw["timeconst_act"]),
        timeconst_deact=float(raw["timeconst_deact"]),
        lmin=float(raw["lmin"]),
        lmax=float(raw["lmax"]),
        vmax=float(raw["vmax"]),
        fpmax=float(raw["fpmax"]),
        fvmax=float(raw["fvmax"]),
        fatigue_rate=float(raw["fatigue_rate"]),
        recovery_rate=float(raw["recovery_rate"]),
        min_torque_scale=float(raw["min_torque_scale"]),
    )


def hill_force_velocity_scale(
    joint_vel: np.ndarray,
    v_max: float = 10.0,
    fv_max: float = 1.2,
) -> np.ndarray:
    """Simplified Hill force-velocity curve: eccentric (v < 0) boosts force, concentric reduces it."""
    norm_v = np.clip(joint_vel / max(v_max, 1e-3), -1.0, 1.0)
    scale = np.where(
        norm_v >= 0.0,
        (1.0 - norm_v) / (1.0 + 2.5 * norm_v),
        1.0 + (fv_max - 1.0) * (-norm_v) / (0.25 - norm_v),
    )
    return np.clip(scale, 0.15, fv_max)


class MuscleFatigueState:
    """Tracks per-joint metabolic fatigue [0, 1] and scales peak actuator torque accordingly."""

    def __init__(self, num_joints: int, cfg: MuscleConfig | None = None):
        self.cfg = cfg or load_muscle_config()
        self.fatigue = np.zeros(num_joints, dtype=np.float32)

    def reset(self) -> None:
        self.fatigue.fill(0.0)

    def step(self, normalized_effort: np.ndarray, dt: float) -> np.ndarray:
        """Advance fatigue state and return per-joint torque multiplier in [min_torque_scale, 1]."""
        effort = np.clip(np.abs(normalized_effort), 0.0, 1.0)
        df = self.cfg.fatigue_rate * (effort**2) - self.cfg.recovery_rate * (1.0 - effort) * self.fatigue
        self.fatigue = np.clip(self.fatigue + df * dt, 0.0, 1.0)
        return 1.0 - (1.0 - self.cfg.min_torque_scale) * self.fatigue


def apply_muscle_actuators(mjcf_root: ET.Element, cfg: MuscleConfig | None = None) -> int:
    """Opt-in MJCF transform: convert <position> actuators to MuJoCo <muscle> elements.

    Returns the number of converted actuators. Does NOT modify files on disk.
    """
    cfg = cfg or load_muscle_config()
    actuator_block = mjcf_root.find("actuator")
    if actuator_block is None:
        return 0
    converted = 0
    for child in list(actuator_block):
        if child.tag != "position":
            continue
        joint = child.get("joint", "")
        name = child.get("name", f"muscle_{joint}")
        force = child.get("forcerange", "-80 80").split()
        peak_force = max(abs(float(force[0])), abs(float(force[-1]))) if force else 80.0
        muscle = ET.Element(
            "muscle",
            {
                "name": name,
                "joint": joint,
                "timeconst": f"{cfg.timeconst_act} {cfg.timeconst_deact}",
                "lmin": str(cfg.lmin),
                "lmax": str(cfg.lmax),
                "vmax": str(cfg.vmax),
                "fpmax": str(cfg.fpmax),
                "fvmax": str(cfg.fvmax),
                "force": f"{peak_force:.1f}",
            },
        )
        idx = list(actuator_block).index(child)
        actuator_block.remove(child)
        actuator_block.insert(idx, muscle)
        converted += 1
    return converted
