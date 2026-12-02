"""Convert UNITE's golden_role_obs.npz (unitree_r1_a5) into JSON for the C++ parity test (Hill.RoleObs.Golden).

    uv run --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5 python tools/golden_export.py

Writes Saved/PoHillKing/golden_unitree_r1_a5.json. Saved/ is untracked: this is derived data, not a copy of UNITE.
It refuses when the contract no longer matches the lock, or when the golden was made for another interface.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract  # noqa: E402

OUT = contract.ROOT / "Saved" / "PoHillKing" / f"golden_{contract.CREATURE}.json"


def golden_path() -> Path:
    return contract.creature_dir() / "golden_role_obs.npz"


def main() -> int:
    contract.load_contract()  # refuses a contract that does not match the lock
    z = np.load(golden_path())
    sha16 = str(z["interface_sha256_16"][0])
    if sha16 != contract.lock_entry()["interface_sha256_16"]:
        print(f"golden is for interface {sha16}, the lock pins {contract.lock_entry()['interface_sha256_16']}")
        return 1
    samples = [
        {
            "joint_pos": json.loads(str(z["joint_pos_json"][i])),
            "joint_vel": json.loads(str(z["joint_vel_json"][i])),
            "pelvis_quat": [float(v) for v in z["pelvis_quat"][i]],
            "pelvis_angvel": [float(v) for v in z["pelvis_angvel"][i]],
            "prev_action": [float(v) for v in z["prev_action"][i]],
            "command": [float(v) for v in z["command"][i]],
            "gait_phase": float(z["gait_phase"][i]),
            "obs": [float(v) for v in z["obs"][i]],
        }
        for i in range(z["obs"].shape[0])
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {"creature": contract.CREATURE, "interface_sha256_16": sha16, "tolerance": 1e-5, "samples": samples}
        ),
        encoding="utf-8",
    )
    print(f"wrote {OUT.relative_to(contract.ROOT).as_posix()}: {len(samples)} states, interface {sha16}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
