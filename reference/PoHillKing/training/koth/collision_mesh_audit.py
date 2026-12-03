"""Automated self-collision & swing-arc audit engine (Item 10).

Uses MuJoCo 4.1.0 and trimesh to sweep all limited hinges across rest pose, T-pose,
and joint-limit swing arcs, reporting non-adjacent capsule penetrations and parent/child
contact violations before Unity import.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import mujoco
import numpy as np
import trimesh


@dataclass
class PenetrationRecord:
    pose_name: str
    geom1: str
    geom2: str
    depth_m: float
    is_adjacent: bool


@dataclass
class AuditReport:
    model_path: str
    num_joints: int
    poses_checked: int
    adjacent_violations: list[PenetrationRecord] = field(default_factory=list)
    non_adjacent_penetrations: list[PenetrationRecord] = field(default_factory=list)
    trimesh_capsule_volume_m3: float = 0.0

    @property
    def passed(self) -> bool:
        return len(self.adjacent_violations) == 0


def _geom_name(model: mujoco.MjModel, geom_id: int) -> str:
    name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, geom_id)
    return name or f"geom_{geom_id}"


def _are_adjacent_bodies(model: mujoco.MjModel, b1: int, b2: int) -> bool:
    if b1 == b2:
        return True
    return int(model.body_parentid[b1]) == b2 or int(model.body_parentid[b2]) == b1


def _estimate_capsule_volume(model: mujoco.MjModel) -> float:
    """Build representative trimesh capsules for robot geoms and sum their volume."""
    total = 0.0
    for g in range(model.ngeom):
        if model.geom_bodyid[g] == 0:
            continue
        if model.geom_type[g] == mujoco.mjtGeom.mjGEOM_CAPSULE:
            radius = float(model.geom_size[g, 0])
            half_len = float(model.geom_size[g, 1])
            if radius > 0.0 and half_len >= 0.0:
                mesh = trimesh.creation.capsule(height=2.0 * half_len, radius=radius, count=(8, 8))
                total += float(mesh.volume)
    return total


def audit_mjcf_collisions(
    model_path: str,
    random_samples: int = 32,
    seed: int = 42,
    depth_threshold: float = 0.005,
) -> AuditReport:
    """Sweep rest pose, joint limits, and random swing poses on an MJCF model."""
    model = mujoco.MjModel.from_xml_path(model_path)
    data = mujoco.MjData(model)

    hinge_ids = [
        j for j in range(model.njnt) if model.jnt_type[j] == mujoco.mjtJoint.mjJNT_HINGE and model.jnt_limited[j]
    ]
    report = AuditReport(
        model_path=model_path,
        num_joints=len(hinge_ids),
        poses_checked=0,
        trimesh_capsule_volume_m3=_estimate_capsule_volume(model),
    )

    def _check_pose(pose_name: str) -> None:
        mujoco.mj_forward(model, data)
        report.poses_checked += 1
        for c in range(data.ncon):
            con = data.contact[c]
            depth = -float(con.dist)
            if depth <= depth_threshold:
                continue
            b1 = int(model.geom_bodyid[con.geom1])
            b2 = int(model.geom_bodyid[con.geom2])
            if b1 == 0 or b2 == 0:
                continue
            adj = _are_adjacent_bodies(model, b1, b2)
            rec = PenetrationRecord(
                pose_name=pose_name,
                geom1=_geom_name(model, int(con.geom1)),
                geom2=_geom_name(model, int(con.geom2)),
                depth_m=depth,
                is_adjacent=adj,
            )
            if adj:
                report.adjacent_violations.append(rec)
            else:
                report.non_adjacent_penetrations.append(rec)

    # 1. Rest pose
    mujoco.mj_resetData(model, data)
    _check_pose("rest")

    # 2. T-pose (zero all hinge joints)
    mujoco.mj_resetData(model, data)
    for j in hinge_ids:
        data.qpos[model.jnt_qposadr[j]] = 0.0
    _check_pose("t_pose")

    # 3. Min / max joint-limit sweeps
    for label, bound_idx in (("limit_min", 0), ("limit_max", 1)):
        mujoco.mj_resetData(model, data)
        for j in hinge_ids:
            data.qpos[model.jnt_qposadr[j]] = model.jnt_range[j, bound_idx]
        _check_pose(label)

    # 4. Random swing-arc samples
    rng = np.random.default_rng(seed)
    for idx in range(random_samples):
        mujoco.mj_resetData(model, data)
        for j in hinge_ids:
            lo, hi = float(model.jnt_range[j, 0]), float(model.jnt_range[j, 1])
            data.qpos[model.jnt_qposadr[j]] = float(rng.uniform(lo, hi))
        _check_pose(f"swing_{idx}")

    return report
