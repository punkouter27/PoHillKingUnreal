"""Profile of the fighter "Matt" (a big 1.85 m adult man with a belly, in a sweatshirt and shorts, from
Assets/Art/Raw/Matt/Matt.glb via scripts/make_matt.py): the numbers koth/build_human.py turns into
assets/matt/matt_mjx.xml. Then `KOTH_ROBOT=matt python -m koth.build_mjcf` builds his scenes exactly as for the G1.
  mass      100 kg (a body-mass index of about 29 at 1.85 m) split by de Leva (1996) segment fractions for men.
  strength  Trump's torques and gains scaled by the gravity torque they work against, mass x height
            (100 kg x 1.85 m vs 102 kg x 1.90 m: x 0.955), so he has the same strength for his size as Trump and
            Grandpa, whose walkers and fighters train on the shared human recipe (env.human_overrides).
  range     full adult ranges of motion (Kim's): he is not old, unlike Trump and Grandpa.
  geometry  a belly well forward of his hips: wide trunk capsules (CAPS) at their vertices' x (LOCAL_X); his sweatshirt
            sleeves and shorts are baggy, so the arm and thigh capsules are capped below the cloth's radius. The rest
            pose has his arms hanging 20 degrees out from the body, so the shoulders need no roll.
"""

from __future__ import annotations

import os
import sys

ROBOT = "matt"
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets", "matt"))
MASS_KG = 100.0
SPAWN_Z = 1.07
LOCAL_X = True
FRACTION = dict(
    head=0.0694,
    chest=0.1596,
    abdomen=0.1633,
    pelvis=0.1117,
    upper_arm=0.0271,
    forearm=0.0162,
    hand=0.0061,
    thigh=0.1416,
    shank=0.0433,
    foot=0.0137,
)
CAPS = dict(pelvis=0.17, abdomen=0.17, chest=0.15, head=0.11, thigh=0.095, upper_arm=0.055, forearm=0.05, hand=0.035)
DEFAULT_POSE = {
    "left_hip_pitch_joint": -0.12,
    "left_knee_joint": 0.24,
    "left_ankle_pitch_joint": -0.12,
    "right_hip_pitch_joint": -0.12,
    "right_knee_joint": 0.24,
    "right_ankle_pitch_joint": -0.12,
    "left_elbow_joint": 0.25,
    "right_elbow_joint": 0.25,
}
# (kp, kv) per default class: Trump's set x 0.955 (gravity torque, see above).
PD_GAINS = {
    "matt": (0, 0),
    "matt_hip": (630, 16),
    "matt_knee": (840, 16),
    "matt_ankle": (167, 5.7),
    "matt_ankle_pitch": (764, 12.4),
    "matt_waist_yaw": (525, 12.4),
    "matt_waist_pitch": (735, 16),
    "matt_waist_roll": (735, 16),
    "matt_shoulder": (134, 4.8),
    "matt_elbow": (95, 3.3),
    "matt_wrist": (24, 0.76),
}
# class: (axis, range, peak torque Nm, armature)
JOINT_CLASSES = {
    "matt_hip": {
        "matt_hip_pitch": ("0 1 0", (-2.1, 0.5), 191, 0.035),
        "matt_hip_roll": ("1 0 0", None, 134, 0.035),
        "matt_hip_yaw": ("0 0 1", (-0.7, 0.7), 67, 0.02),
    },
    "matt_knee": ("0 1 0", (-0.05, 2.4), 191, 0.035),
    "matt_ankle": {
        "matt_ankle_pitch": ("0 1 0", (-0.5, 0.8), 143, 0.02),
        "matt_ankle_roll": ("1 0 0", (-0.4, 0.4), 43, 0.01),
    },
    "matt_waist_yaw": ("0 0 1", (-0.8, 0.8), 76, 0.035),
    "matt_waist_roll": ("1 0 0", (-0.45, 0.45), 134, 0.035),
    "matt_waist_pitch": ("0 1 0", (-0.4, 1.0), 191, 0.035),
    "matt_shoulder": {
        "matt_shoulder_pitch": ("0 1 0", (-3.0, 0.9), 67, 0.008),
        "matt_shoulder_roll": ("1 0 0", None, 62, 0.008),
        "matt_shoulder_yaw": ("0 0 1", (-1.4, 1.4), 38, 0.005),
    },
    "matt_elbow": ("0 -1 0", (0.0, 2.5), 53, 0.006),
    "matt_wrist": {
        "matt_wrist_roll": ("0 0 1", (-1.4, 1.4), 11.5, 0.0015),
        "matt_wrist_pitch": ("0 1 0", (-1.0, 1.0), 9.5, 0.0015),
        "matt_wrist_yaw": ("1 0 0", (-0.4, 0.4), 9.5, 0.0015),
    },
}
SIDE_RANGE = {
    "hip_roll": (-0.4, 0.8),
    "shoulder_roll": (-0.4, 2.6),
}  # left side; mirrored for the right (-0.35 brings his arm to his side)
DUMMY = dict(hip=0.7, waist=0.9, shoulder=0.35, wrist=0.08, ankle=0.25)  # kg of each in-between link


def build() -> str:
    from koth import build_human

    return build_human.build(sys.modules[__name__])


if __name__ == "__main__":
    build()
