"""Validate Blender/glTFast fighter rig manifest against canonical MJCF joint order (Item 18)."""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MANIFEST_PATH = os.path.join(ROOT, "Training", "config", "rig_manifest.json")

CANONICAL_JOINTS = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "waist_yaw_joint",
    "waist_roll_joint",
    "waist_pitch_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_roll_joint",
    "left_wrist_pitch_joint",
    "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_roll_joint",
    "right_wrist_pitch_joint",
    "right_wrist_yaw_joint",
]


def validate_manifest(path: str = MANIFEST_PATH) -> list[str]:
    errors: list[str] = []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("canonical_joint_count") != len(CANONICAL_JOINTS):
        errors.append(f"canonical_joint_count != {len(CANONICAL_JOINTS)}")
    for alias_joint in data.get("joint_aliases", {}):
        if alias_joint not in CANONICAL_JOINTS:
            errors.append(f"Unknown joint in joint_aliases: {alias_joint}")
    for body_name, spec in data.get("bodies", {}).items():
        if not spec.get("pelvis_bone"):
            errors.append(f"Body {body_name} missing pelvis_bone")
    return errors


if __name__ == "__main__":
    errs = validate_manifest()
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    print("Rig manifest OK.")
