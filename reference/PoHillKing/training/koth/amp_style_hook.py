"""AMP style conditioning & ONNX export-safety adapter (Item 16).

Wraps koth.amp.MotionPrior so style rewards are logged under rew/amp_style and verifies
that exported ONNX policy graphs contain zero discriminator parameters.
"""

from __future__ import annotations

from dataclasses import dataclass

import onnx
import torch

from koth.amp import style_reward


@dataclass
class AmpStyleConfig:
    enabled: bool = False
    weight: float = 0.5
    style_key: str = "rew/amp_style"
    clip_min: float = 0.0
    clip_max: float = 1.0


class AmpStyleHook:
    """Computes weighted style bonus and tracks rolling TensorBoard metrics."""

    def __init__(self, cfg: AmpStyleConfig | None = None):
        self.cfg = cfg or AmpStyleConfig()
        self._last_mean: float = 0.0

    def compute_bonus(self, disc_logits: torch.Tensor, ctrl_dt: float) -> torch.Tensor:
        if not self.cfg.enabled:
            return torch.zeros_like(disc_logits)
        raw = style_reward(disc_logits).clamp(self.cfg.clip_min, self.cfg.clip_max)
        bonus = self.cfg.weight * float(ctrl_dt) * raw
        self._last_mean = float(bonus.mean().item()) if bonus.numel() else 0.0
        return bonus

    def telemetry(self) -> dict[str, float]:
        return {self.cfg.style_key: self._last_mean}


def verify_onnx_discriminator_stripped(onnx_path: str) -> bool:
    """Return True iff the exported ONNX graph contains no AMP discriminator weights."""
    model = onnx.load(onnx_path)
    for init in model.graph.initializer:
        lower = init.name.lower()
        if "discriminator" in lower or "amp_" in lower:
            return False
    return True
