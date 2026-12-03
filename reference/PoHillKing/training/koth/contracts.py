"""Cross-language Pydantic v2 contract & schema validator (Item 19).

Enforces single-source-of-truth parity across Training/config/*.json and Unity
ScriptableObject assets (Assets/_Project/Data/Resources/RewardWeights.asset).
"""

from __future__ import annotations

import json
import os
import re

from pydantic import BaseModel, Field, model_validator

REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
REWARD_JSON = os.path.join(REPO_ROOT, "Training", "config", "reward_penalties.json")
MUSCLE_JSON = os.path.join(REPO_ROOT, "Training", "config", "muscle_actuators.json")
RIG_MANIFEST_JSON = os.path.join(REPO_ROOT, "Training", "config", "rig_manifest.json")
UNITY_REWARD_ASSET = os.path.join(REPO_ROOT, "Assets", "_Project", "Data", "Resources", "RewardWeights.asset")


class RewardPenaltiesContract(BaseModel):
    ang_vel_xy: float = Field(..., le=0.0)
    action_rate: float = Field(..., le=0.0)
    feet_slip: float = Field(..., le=0.0)
    joint_vel: float = Field(..., le=0.0)
    joint_torque: float = Field(..., le=0.0)


class MuscleActuatorsContract(BaseModel):
    enabled_by_default: bool = False
    timeconst_act: float = Field(..., gt=0.0)
    timeconst_deact: float = Field(..., gt=0.0)
    lmin: float = Field(..., gt=0.0)
    lmax: float = Field(..., gt=0.0)
    vmax: float = Field(..., gt=0.0)
    fpmax: float = Field(..., gt=0.0)
    fvmax: float = Field(..., gt=0.0)
    fatigue_rate: float = Field(..., ge=0.0)
    recovery_rate: float = Field(..., ge=0.0)
    min_torque_scale: float = Field(..., gt=0.0, le=1.0)

    @model_validator(mode="after")
    def _check_lengths(self) -> MuscleActuatorsContract:
        if self.lmin >= self.lmax:
            raise ValueError("lmin must be strictly less than lmax")
        return self


class RigBodyContract(BaseModel):
    raw_source: str
    unity_prefab_dir: str
    pelvis_bone: str
    left_foot_body: str
    right_foot_body: str


class RigManifestContract(BaseModel):
    schema_version: str
    canonical_joint_count: int = Field(..., ge=1)
    bodies: dict[str, RigBodyContract]
    joint_aliases: dict[str, str]


def parse_unity_reward_weights(asset_path: str = UNITY_REWARD_ASSET) -> RewardPenaltiesContract:
    """Parse Unity YAML RewardWeights.asset without requiring PyYAML."""
    with open(asset_path, encoding="utf-8") as f:
        text = f.read()

    def _grab(key: str) -> float:
        m = re.search(rf"^\s*{key}:\s*([-+0-9.eE]+)\s*$", text, re.MULTILINE)
        if not m:
            raise ValueError(f"Missing key {key} in {asset_path}")
        return float(m.group(1))

    return RewardPenaltiesContract(
        ang_vel_xy=_grab("angVelXy"),
        action_rate=_grab("actionRate"),
        feet_slip=_grab("feetSlip"),
        joint_vel=_grab("jointVel"),
        joint_torque=_grab("jointTorque"),
    )


def validate_all_contracts() -> dict[str, bool]:
    """Validate all JSON configs and assert exact parity with Unity RewardWeights.asset."""
    with open(REWARD_JSON, encoding="utf-8") as f:
        py_rewards = RewardPenaltiesContract(**json.load(f))
    unity_rewards = parse_unity_reward_weights()

    for field_name in RewardPenaltiesContract.model_fields:
        pv = getattr(py_rewards, field_name)
        uv = getattr(unity_rewards, field_name)
        if abs(pv - uv) > 1e-9:
            raise ValueError(f"Reward weight drift on {field_name}: python={pv} vs unity={uv}")

    with open(MUSCLE_JSON, encoding="utf-8") as f:
        MuscleActuatorsContract(**json.load(f))

    with open(RIG_MANIFEST_JSON, encoding="utf-8") as f:
        RigManifestContract(**json.load(f))

    return {
        "reward_penalties_parity": True,
        "muscle_actuators_schema": True,
        "rig_manifest_schema": True,
    }


if __name__ == "__main__":
    print(json.dumps(validate_all_contracts(), indent=2))
