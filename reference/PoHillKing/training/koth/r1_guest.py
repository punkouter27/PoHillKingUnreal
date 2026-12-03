"""A guest creature on this app's hill: the Unitree R1 driven by an UNCHANGED portable UNITE brain.

    cd Training
    .venv/Scripts/python.exe -m koth.r1_guest --policy <policy.onnx> [--seconds 30] [--replay trace.npz] [--json out]

What is this app's, and what is the brain's:

* **This app's:** the hill (``assets/g1/scene_koth_1p.xml``: the arena dome mesh ``arena.stl`` with its 5 m flat
  plateau, the light and the parked projectile pool, re-pinned every physics step exactly like ``koth.cpu_sim``),
  the 131-float role-interface builder below (``RoleObs`` / ``RoleActionMap``, written for this repo from the
  contract; this repo had no 131 builder before), and the MuJoCo loop (``mujoco`` 3.15.0, this repo's pin).
* **The brain's:** the ``.onnx`` + its sidecar, read in place (never copied, never re-exported), and the R1
  creature + contract read from ``<workspace>/PoPunkouterSoftware/docs/unite`` (R26/R27: read, never vendored).

The hill scene is mounted without the G1 fighter (its bodies, actuators, default classes, meshes and every
contact exclude naming its bodies -- the R1 has none of them) and without its ``<option>``: the creature
contract's physics option is applied instead and asserted after compile (R15). Nothing else about the hill changes
(arena friction 0.6, condim 3). The R1 stands on the centre of the flat plateau (slope 0), clear of the pool.

Scenario: stand ``--seconds`` at command 0 with a base velocity kick every 5 s. Fall = pelvis height above the
ground below 0.55 x home, or |g_z| < 0.3 (R36).

R14: the loader compares the sidecar with the contract and refuses on any mismatch (no override): a refused brain
never acts, and the JSON records the refusal with the three hashes on both sides.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass

import mujoco
import numpy as np

from koth import rules

TRAINING = pathlib.Path(__file__).resolve().parents[1]
HILL = TRAINING / "assets" / "g1" / "scene_koth_1p.xml"  # this app's one-fighter hill
ARENA_STL = TRAINING / "assets" / "g1" / "assets" / "arena.stl"
APP_PREFIX = "a_"  # the G1 fighter's body/joint prefix in the hill scene
UNITE = TRAINING.parents[1] / "PoPunkouterSoftware" / "docs" / "unite"
CREATURE = "unitree_r1_a5"
CREATURE_DIR = UNITE / "creatures" / CREATURE
VERIFY = UNITE / "tools" / "verify_policy.py"

ROLE_SLOTS = (
    "joint_pos_rel",
    "joint_vel",
    "prev_action",
    "base_ang_vel",
    "projected_gravity",
    "velocity_commands",
    "gait_phase",
    "role_mask",
    "morphology_onehot",
)
DEFAULT_GAIT_PERIOD_S = 0.8  # used only when the sidecar carries no gait_period_s
MOVING_COMMAND_THRESHOLD = 0.1  # contract slot rule: gait phase is 0 while |command| < 0.1
PUSHES = ((0.0, 0.5), (0.5, 0.0), (0.0, -0.5), (-0.5, 0.0))  # m/s, one every PUSH_EVERY_S
PUSH_EVERY_S = 5.0
SPAWN_XY = (0.0, 0.0)  # centre of the flat plateau (radius rules.PLATEAU_R)
FALL_HEIGHT_FRAC, FALL_GZ = 0.55, 0.3
INTEGRATORS = {0: "Euler", 1: "RK4", 2: "implicit", 3: "implicitfast"}
CONES = {0: "pyramidal", 1: "elliptic"}
SOLVERS = {0: "PGS", 1: "CG", 2: "Newton"}
JACOBIANS = {0: "dense", 1: "sparse", 2: "auto"}


class ContractMismatch(RuntimeError):
    """The policy does not match the contract it would drive (R14): refuse, never degrade."""


# ---------------------------------------------------------------- contract


def load_contract() -> dict:
    p = CREATURE_DIR / "contract.json"
    if not p.is_file():
        raise SystemExit(f"no UNITE contract for {CREATURE} at {p}; stop and report (R28)")
    return json.loads(p.read_text(encoding="utf-8"))


def quat_to_mat(q: Sequence[float]) -> np.ndarray:
    """(w, x, y, z) -> 3x3 rotation, MuJoCo convention."""
    w, x, y, z = (float(v) for v in q)
    n = w * w + x * x + y * y + z * z
    if n < 1e-12:
        return np.eye(3)
    s = 2.0 / n
    return np.array(
        [
            [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
            [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
            [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)],
        ]
    )


def projected_gravity(quat: Sequence[float]) -> np.ndarray:
    """World (0, 0, -1) in the body frame: R^T g."""
    return quat_to_mat(quat).T @ np.array([0.0, 0.0, -1.0])


# ---------------------------------------------------------------- the 131-float role interface


@dataclass
class RoleState:
    """The inputs the universal observation needs, in the caller's joint order."""

    q: np.ndarray
    dq: np.ndarray
    imu_quat: np.ndarray  # (w, x, y, z) of the root body in the world
    gyro: np.ndarray  # free-joint angular velocity, already body frame

    @classmethod
    def from_mjdata(cls, d, qadr: np.ndarray, vadr: np.ndarray, root_q: int, root_v: int) -> RoleState:
        return cls(
            q=np.asarray(d.qpos[qadr], dtype=np.float64).copy(),
            dq=np.asarray(d.qvel[vadr], dtype=np.float64).copy(),
            imu_quat=np.asarray(d.qpos[root_q + 3 : root_q + 7], dtype=np.float64).copy(),
            gyro=np.asarray(d.qvel[root_v + 3 : root_v + 6], dtype=np.float64).copy(),
        )


class RoleObs:
    """131 floats in contract.roles.canonical_order; zero where the creature has no joint for a role (R6/R8).
    Layout, scales, mask, defaults and the one-hot all come from the contract."""

    def __init__(self, contract: dict, joint_names: Sequence[str]):
        self.roles = list(contract["roles"]["canonical_order"])
        self.n_roles = len(self.roles)
        self.mask = np.asarray(contract["roles"]["mask"], dtype=np.float32)
        self.slots = {
            s["name"]: (int(s["start"]), int(s["size"]), float(s["scale"])) for s in contract["observation"]["slots"]
        }
        missing = [n for n in ROLE_SLOTS if n not in self.slots]
        if missing or len(self.slots) != len(ROLE_SLOTS):
            raise ContractMismatch(f"contract observation slots {list(self.slots)} are not the 9 role slots")
        self.n_obs = int(contract["observation"]["n_obs"])
        if sum(size for _, size, _ in self.slots.values()) != self.n_obs:
            raise ContractMismatch("contract slot sizes do not add up to n_obs")
        self.onehot_size = int(contract["roles"]["morphology_onehot_size"])
        self.morphology_id = int(contract["roles"]["morphology_id"])
        index = {n: i for i, n in enumerate(joint_names)}
        self.joint_of_role: dict[int, int] = {}
        self.default_of_role = np.zeros(self.n_roles, dtype=np.float64)
        for j in contract["morphology"]["joints"]:
            role = j.get("role")
            if role in self.roles and j["name"] in index:
                r = self.roles.index(role)
                self.joint_of_role[r] = index[j["name"]]
                self.default_of_role[r] = float(j.get("default") or 0.0)

    def build_phase(self, state: RoleState, prev_action, command, phase: float) -> np.ndarray:
        """phase is the gait fraction p in [0, 1); gait = [sin 2 pi p, cos 2 pi p], zero while |cmd| < 0.1."""
        pos = np.zeros(self.n_roles, dtype=np.float64)
        vel = np.zeros(self.n_roles, dtype=np.float64)
        act = np.zeros(self.n_roles, dtype=np.float64)
        prev = np.zeros(self.n_roles) if prev_action is None else np.asarray(prev_action, dtype=np.float64).reshape(-1)
        for r in range(self.n_roles):
            if self.mask[r] == 0 or r not in self.joint_of_role:
                continue
            j = self.joint_of_role[r]
            pos[r] = float(state.q[j]) - self.default_of_role[r]
            vel[r] = float(state.dq[j])
            act[r] = float(prev[r])  # raw policy output, no clip
        cmd = np.zeros(3, dtype=np.float64)
        if command is not None:
            c = np.asarray(command, dtype=np.float64).reshape(-1)
            cmd[: min(3, c.shape[0])] = c[:3]
        if float(np.linalg.norm(cmd)) >= MOVING_COMMAND_THRESHOLD:
            gait = np.array([math.sin(2.0 * math.pi * phase), math.cos(2.0 * math.pi * phase)])
        else:
            gait = np.zeros(2)
        onehot = np.zeros(self.onehot_size, dtype=np.float64)
        if 0 <= self.morphology_id < self.onehot_size:
            onehot[self.morphology_id] = 1.0
        blocks = {
            "joint_pos_rel": pos,
            "joint_vel": vel,
            "prev_action": act,
            "base_ang_vel": np.asarray(state.gyro, dtype=np.float64).reshape(3),
            "projected_gravity": projected_gravity(state.imu_quat),
            "velocity_commands": cmd,
            "gait_phase": gait,
            "role_mask": self.mask.astype(np.float64),
            "morphology_onehot": onehot,
        }
        obs = np.zeros(self.n_obs, dtype=np.float32)
        for name, values in blocks.items():
            start, size, scale = self.slots[name]
            if len(values) != size:
                raise ContractMismatch(f"slot {name}: built {len(values)} values, contract says {size}")
            obs[start : start + size] = values * scale
        return obs

    def build(self, state: RoleState, prev_action, command, t: float, period_s: float) -> np.ndarray:
        return self.build_phase(state, prev_action, command, (t / period_s) % 1.0)


class RoleActionMap:
    """28 raw role actions -> joint targets: clip(default + a * action_scale, soft_lo, soft_hi) (R7); masked roles
    and joints without a role are PD-held at their contract default. The raw action itself is never clipped."""

    def __init__(self, contract: dict, joint_names: Sequence[str]):
        self.roles = list(contract["roles"]["canonical_order"])
        self.mask = np.asarray(contract["roles"]["mask"], dtype=np.float64)
        factor = float(contract["action"]["soft_limit_factor"])
        n = len(joint_names)
        index = {nm: i for i, nm in enumerate(joint_names)}
        self.q_default, self.scale = np.zeros(n), np.zeros(n)
        self.lo, self.hi = np.zeros(n), np.zeros(n)
        self.joint_of_role: dict[int, int] = {}
        for j in contract["morphology"]["joints"]:
            i = index.get(j["name"])
            if i is None:
                continue
            lo, hi = (float(x) for x in j["range"])
            mid, half = 0.5 * (lo + hi), 0.5 * (hi - lo) * factor  # soft limits: the central `factor` of the range
            self.q_default[i] = float(j.get("default") or 0.0)
            self.scale[i] = float(j["action_scale"])
            self.lo[i], self.hi[i] = mid - half, mid + half
            if j.get("role") in self.roles:
                self.joint_of_role[self.roles.index(j["role"])] = i

    def targets(self, action) -> np.ndarray:
        a = np.asarray(action, dtype=np.float64).reshape(-1)
        if a.shape[0] != len(self.roles):
            raise ContractMismatch(f"action has {a.shape[0]} values, the role interface wants {len(self.roles)}")
        q = self.q_default.copy()
        for r, j in self.joint_of_role.items():
            if self.mask[r] != 0:
                q[j] = min(max(self.q_default[j] + a[r] * self.scale[j], self.lo[j]), self.hi[j])
        return q


# ---------------------------------------------------------------- the brain (R10/R13/R14)


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Brain:
    """onnxruntime CPU session + its sidecar, checked against the contract before it may act (R14)."""

    def __init__(self, path: pathlib.Path, contract: dict):
        import onnxruntime as ort

        self.path = path
        self.sha256 = _sha256(path)
        self.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp, out = self.session.get_inputs()[0], self.session.get_outputs()[0]
        self.input_name = inp.name
        self.io = (int(inp.shape[-1]), int(out.shape[-1]))
        sc_path = path.with_suffix(".json")
        self.sidecar = json.loads(sc_path.read_text(encoding="utf-8")) if sc_path.is_file() else None
        sc = self.sidecar or {}
        self.trained_for = sc.get("creature")
        self.foreign = bool(self.trained_for) and self.trained_for != contract["creature"]  # R13
        self.problems = self._problems(contract, sc_path)
        self.gait_period_s = float(sc.get("gait_period_s") or DEFAULT_GAIT_PERIOD_S)

    def _problems(self, c: dict, sc_path: pathlib.Path) -> list[str]:
        want = (int(c["observation"]["n_obs"]), int(c["action"]["n_action"]))
        problems = []
        if self.io != want:
            problems.append(f"policy io {self.io[0]}->{self.io[1]} is not the role interface {want[0]}->{want[1]}")
        sc = self.sidecar
        if sc is None:
            return problems + [f"{self.path.name} has no sidecar ({sc_path.name}); R10 requires one"]
        keys = ("interface_sha256",) if self.foreign else ("interface_sha256", "morphology_sha256", "physics_sha256")
        for k in keys:
            if sc.get(k) != c["hashes"][k]:
                problems.append(f"sidecar {k} = {sc.get(k)} but contract has {c['hashes'][k]}")
        if sc.get("policy_sha256") != self.sha256:
            problems.append(f"sidecar policy_sha256 = {sc.get('policy_sha256')} but the onnx is {self.sha256}")
        for k, want_n in (("n_obs", want[0]), ("n_action", want[1])):
            if int(sc.get(k, -1)) != want_n:
                problems.append(f"sidecar {k} {sc.get(k)} != contract {want_n}")
        return problems

    def act(self, obs) -> np.ndarray:
        x = np.asarray(obs, np.float32).reshape(1, -1)
        return np.asarray(self.session.run(None, {self.input_name: x})[0], np.float32).reshape(-1)

    def r14(self, contract: dict) -> dict:
        sc = self.sidecar or {}
        keys = ("interface_sha256", "morphology_sha256", "physics_sha256")
        return {
            "verdict": "refused" if self.problems else "accepted",
            "problems": self.problems,
            "sidecar": {k: sc.get(k) for k in keys},
            "contract": {k: contract["hashes"][k] for k in keys},
        }


# ---------------------------------------------------------------- the host scene


def hill_parts() -> tuple[list[ET.Element], set[str]]:
    """This app's hill minus the G1 fighter: the worldbody children to keep and the body names they define."""
    src = ET.parse(HILL).getroot()
    keep = []
    for el in src.find("worldbody"):
        if el.tag == "body" and el.get("name", "").startswith(APP_PREFIX):
            continue  # the G1 fighter
        keep.append(copy.deepcopy(el))
    bodies = {b.get("name") for el in keep for b in el.iter("body")}
    return keep, bodies


def host_xml(contract: dict, keyframe: list[float] | None) -> str:
    o = contract["physics"]["option"]
    keep, host_bodies = hill_parts()
    creature_bodies = set(contract["morphology"]["bodies"])
    root = ET.Element("mujoco", model=f"hill_with_{CREATURE}")
    ET.SubElement(
        root, "compiler", angle="radian", autolimits="true"
    )  # R3; no assetdir (the hill's one mesh is absolute)
    asset = ET.SubElement(root, "asset")
    ET.SubElement(asset, "mesh", name="arena", file=ARENA_STL.as_posix())
    wb = ET.SubElement(root, "worldbody")
    wb.extend(keep)
    # contact pairs/excludes of the hill that name bodies absent here (all of them name the G1's) are stripped
    src_contact = ET.parse(HILL).getroot().find("contact")
    kept_contact = [
        copy.deepcopy(e)
        for e in (src_contact if src_contact is not None else [])
        if all(e.get(k) in host_bodies | creature_bodies for k in ("body1", "body2") if e.get(k))
        and e.tag != "pair"  # pairs name geoms of the G1
    ]
    if kept_contact:
        ET.SubElement(root, "contact").extend(kept_contact)
    ET.SubElement(root, "include", file=(CREATURE_DIR / "creature.xml").as_posix())
    ET.SubElement(
        root,
        "option",
        timestep=f"{o['timestep']!r}",
        integrator=INTEGRATORS[int(o["integrator"])],
        cone=CONES[int(o["cone"])],
        solver=SOLVERS[int(o["solver"])],
        jacobian=JACOBIANS[int(o["jacobian"])],
        iterations=str(int(o["iterations"])),
        ls_iterations=str(int(o["ls_iterations"])),
        impratio=f"{o['impratio']!r}",
        tolerance=f"{o['tolerance']!r}",
        gravity=" ".join(f"{g!r}" for g in o["gravity"]),
        o_solref=" ".join(f"{v!r}" for v in o["o_solref"]),
        o_solimp=" ".join(f"{v!r}" for v in o["o_solimp"]),
        o_friction=" ".join(f"{v!r}" for v in o["o_friction"]),
    )
    if keyframe is not None:
        kf = ET.SubElement(root, "keyframe")
        ET.SubElement(kf, "key", name="home", qpos=" ".join(f"{v:.9g}" for v in keyframe))
    return ET.tostring(root, encoding="unicode")


def compile_host(contract: dict) -> tuple[mujoco.MjModel, str]:
    """Compile once to learn the qpos layout, then again with the home keyframe from the contract defaults."""
    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / "host.xml"
        path.write_text(host_xml(contract, None), encoding="utf-8")
        m0 = mujoco.MjModel.from_xml_path(str(path))
        key = m0.qpos0.copy()  # the hill's pool boxes stay at their park pose
        fj = mujoco.mj_name2id(m0, mujoco.mjtObj.mjOBJ_JOINT, "floating_base_joint")
        rq = int(m0.jnt_qposadr[fj])
        root_z = float(contract["morphology"]["bodies"][contract["morphology"]["root_body"]]["pos"][2])
        ground = float(rules.ground_z(math.hypot(*SPAWN_XY)))
        key[rq : rq + 7] = [SPAWN_XY[0], SPAWN_XY[1], ground + root_z, 1.0, 0.0, 0.0, 0.0]
        for j in contract["morphology"]["joints"]:
            key[m0.jnt_qposadr[mujoco.mj_name2id(m0, mujoco.mjtObj.mjOBJ_JOINT, j["name"])]] = float(
                j.get("default") or 0.0
            )
        text = host_xml(contract, key.tolist())
        path.write_text(text, encoding="utf-8")
        m = mujoco.MjModel.from_xml_path(str(path))
    return m, text


def assert_physics(m: mujoco.MjModel, contract: dict) -> dict:
    """R15: every number of the contract's option block survived the include, and timestep x decimation = control_dt."""
    o, ph = contract["physics"]["option"], contract["physics"]
    got = {
        "timestep": m.opt.timestep,
        "integrator": int(m.opt.integrator),
        "cone": int(m.opt.cone),
        "solver": int(m.opt.solver),
        "jacobian": int(m.opt.jacobian),
        "iterations": int(m.opt.iterations),
        "ls_iterations": int(m.opt.ls_iterations),
        "impratio": m.opt.impratio,
        "tolerance": m.opt.tolerance,
        "gravity": list(m.opt.gravity),
        "o_solref": list(m.opt.o_solref),
        "o_solimp": list(m.opt.o_solimp),
        "o_friction": list(m.opt.o_friction),
    }
    for k, want in o.items():
        v = got[k]
        bad = (
            not np.allclose(np.asarray(v, float), np.asarray(want, float), rtol=0, atol=1e-12)
            if isinstance(v, list)
            else abs(float(v) - float(want)) > 1e-12
        )
        if bad:
            raise SystemExit(f"R15: model {k} = {v}, contract says {want}")
    if (
        abs(ph["timestep"] * ph["decimation"] - ph["control_dt"]) > 1e-12
        or abs(m.opt.timestep - ph["timestep"]) > 1e-12
    ):
        raise SystemExit("R19: timestep x decimation != control_dt")
    return {k: (list(map(float, v)) if isinstance(v, list) else float(v)) for k, v in got.items()}


def _name(m, obj, i) -> str:
    return mujoco.mj_id2name(m, obj, i) or ""


def foreign_contacts(m: mujoco.MjModel, d: mujoco.MjData, creature_bodies: set[str]) -> list[str]:
    """Contacts between the R1 and anything but the arena (should be none at spawn)."""
    out = []
    for c in d.contact[: d.ncon]:
        b1 = _name(m, mujoco.mjtObj.mjOBJ_BODY, int(m.geom_bodyid[c.geom1]))
        b2 = _name(m, mujoco.mjtObj.mjOBJ_BODY, int(m.geom_bodyid[c.geom2]))
        g1, g2 = _name(m, mujoco.mjtObj.mjOBJ_GEOM, c.geom1), _name(m, mujoco.mjtObj.mjOBJ_GEOM, c.geom2)
        r1 = (b1 in creature_bodies, b2 in creature_bodies)
        if any(r1) and not all(r1) and "arena" not in (g1, g2):
            out.append(f"{g1 or b1}/{g2 or b2}")
    return out


# ---------------------------------------------------------------- run, replay, verify


def run(brain: Brain, contract: dict, seconds: float) -> dict:
    m, _ = compile_host(contract)
    physics = assert_physics(m, contract)
    d = mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m, d, 0)
    mujoco.mj_forward(m, d)
    creature_bodies = set(contract["morphology"]["bodies"])
    clash = foreign_contacts(m, d, creature_bodies)
    if clash:
        raise SystemExit(f"the R1 spawns touching {clash}")
    names = [j["name"] for j in contract["morphology"]["joints"]]
    obs_b, act_b = RoleObs(contract, names), RoleActionMap(contract, names)
    J = mujoco.mjtObj.mjOBJ_JOINT
    qadr = np.array([m.jnt_qposadr[mujoco.mj_name2id(m, J, n)] for n in names])
    vadr = np.array([m.jnt_dofadr[mujoco.mj_name2id(m, J, n)] for n in names])
    act_ids = np.array(
        [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_ACTUATOR, j["actuator"]) for j in contract["morphology"]["joints"]]
    )
    if (act_ids < 0).any():
        raise SystemExit("an actuator named by the contract is missing from the compiled model")
    fj = mujoco.mj_name2id(m, J, "floating_base_joint")
    rq, rv = int(m.jnt_qposadr[fj]), int(m.jnt_dofadr[fj])
    boxes = [
        (int(m.jnt_qposadr[j]), int(m.jnt_dofadr[j]))
        for j in range(m.njnt)
        if _name(m, J, j).startswith("box") and int(m.jnt_type[j]) == int(mujoco.mjtJoint.mjJNT_FREE)
    ]
    parked = [d.qpos[q : q + 7].copy() for q, _ in boxes]  # koth.cpu_sim.park / pin, without the torch import

    def height():
        return float(d.qpos[rq + 2] - rules.ground_z(math.hypot(d.qpos[rq], d.qpos[rq + 1])))

    dec, dt = int(contract["physics"]["decimation"]), float(contract["physics"]["control_dt"])
    home_h = height()
    xy0 = d.qpos[rq : rq + 2].copy()
    prev = np.zeros(len(obs_b.roles), np.float32)
    cmd = (0.0, 0.0, 0.0)
    falls, fallen, worst_tilt, max_abs_a, clip_lo, clip_hi = 0, False, 0.0, 0.0, *contract["action"]["clip"]
    beyond_clip = 0
    steps, every = int(round(seconds / dt)), int(round(PUSH_EVERY_S / dt))
    for k in range(steps):
        if k > 0 and k % every == 0:
            dv = PUSHES[(k // every - 1) % len(PUSHES)]
            d.qvel[rv] += dv[0]
            d.qvel[rv + 1] += dv[1]
        state = RoleState.from_mjdata(d, qadr, vadr, rq, rv)
        a = brain.act(obs_b.build(state, prev, cmd, k * dt, brain.gait_period_s))
        max_abs_a = max(max_abs_a, float(np.abs(a).max()))
        beyond_clip += int(((a < clip_lo) | (a > clip_hi)).any())
        d.ctrl[act_ids] = act_b.targets(a)
        for _ in range(dec):
            for (q, dof), pk in zip(boxes, parked):
                d.qpos[q : q + 7] = pk
                d.qvel[dof : dof + 6] = 0
            mujoco.mj_step(m, d)
        prev = a
        g = projected_gravity(d.qpos[rq + 3 : rq + 7])
        worst_tilt = max(worst_tilt, float(np.degrees(np.arccos(np.clip(-g[2], -1, 1)))))
        down = height() < FALL_HEIGHT_FRAC * home_h or abs(g[2]) < FALL_GZ
        falls += int(down and not fallen)
        fallen = bool(down)
    arena = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "arena")
    r_end = float(math.hypot(d.qpos[rq], d.qpos[rq + 1]))
    return {
        "scene": "Training/assets/g1/scene_koth_1p.xml (the hill: arena.stl dome + light + parked pool; G1 fighter, "
        "its defaults/assets/actuators/excludes and <option> stripped) + UNITE unitree_r1_a5 creature.xml by path",
        "mujoco_runtime": mujoco.__version__,
        "mujoco_contract": contract["physics"]["mujoco"],
        "physics_option_asserted": physics,
        "ground": {
            "geom": "arena (mesh, this app's hill)",
            "friction": [float(x) for x in m.geom_friction[arena]],
            "condim": int(m.geom_condim[arena]),
            "solref": [float(x) for x in m.geom_solref[arena]],
            "solimp": [float(x) for x in m.geom_solimp[arena]],
            "priority": int(m.geom_priority[arena]),
            "cone": CONES[int(m.opt.cone)],
            "plateau_radius_m": rules.PLATEAU_R,
            "spawn_xy": list(SPAWN_XY),
            "slope_deg_at_spawn": float(np.degrees(np.arctan(rules.ground_slope(math.hypot(*SPAWN_XY))))),
            "slope_deg_at_end": float(np.degrees(np.arctan(rules.ground_slope(r_end)))),
        },
        "spawn_clear": True,
        "creature_mass_kg": round(
            float(sum(m.body_mass[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, b)] for b in creature_bodies)), 3
        ),
        "seconds": seconds,
        "command": list(cmd),
        "pushes_mps": [list(p) for p in PUSHES],
        "falls": falls,
        "standing_at_end": not fallen,
        "height_start_end": [round(home_h, 3), round(height(), 3)],
        "worst_tilt_deg": round(worst_tilt, 2),
        "drift_m": round(float(np.linalg.norm(d.qpos[rq : rq + 2] - xy0)), 3),
        "max_abs_raw_action": round(max_abs_a, 4),
        "ticks_with_action_outside_contract_clip": beyond_clip,
    }


def replay(brain: Brain, contract: dict, trace: pathlib.Path) -> dict:
    """Same sensor stream -> same 131 floats -> same 28 actions, in this app's code. The trace has no command field;
    the recording scenario is command 0, so command 0 is replayed. A brain refused under R14 never runs: then only the
    observations are recomputed (that half needs no brain) and the action comparison is reported as not run."""
    acts = not brain.problems
    z = np.load(trace)
    names = [str(n) for n in z["joint_names"]]
    b = RoleObs(contract, names)
    obs_err = act_err = 0.0
    for i in range(z["obs"].shape[0]):
        s = RoleState(q=z["q"][i], dq=z["dq"][i], imu_quat=z["quat"][i], gyro=z["gyro"][i])
        obs = b.build(s, z["prev"][i], (0.0, 0.0, 0.0), float(z["t"][i]), brain.gait_period_s)
        obs_err = max(obs_err, float(np.abs(obs - z["obs"][i]).max()))
        if acts:
            act_err = max(act_err, float(np.abs(brain.act(obs) - z["act"][i]).max()))
    return {
        "trace": str(trace),
        "replayed_steps": int(z["obs"].shape[0]),
        "max_obs_diff": obs_err,
        "obs_identical_to_1e-5": bool(obs_err <= 1e-5),
        "max_action_diff": act_err if acts else None,
        "actions": "compared" if acts else "not run: brain refused (R14)",
        "identical_to_1e-5": bool(obs_err <= 1e-5 and act_err <= 1e-5) if acts else None,
    }


def golden_parity(contract: dict) -> dict:
    """Reproduce the creature's golden_role_obs.npz with this builder (R12)."""
    path = CREATURE_DIR / "golden_role_obs.npz"
    if not path.is_file():
        return {"golden": None}
    z = np.load(path)
    names = [j["name"] for j in contract["morphology"]["joints"]]
    b = RoleObs(contract, names)
    worst = 0.0
    for i in range(z["obs"].shape[0]):
        jp, jv = json.loads(str(z["joint_pos_json"][i])), json.loads(str(z["joint_vel_json"][i]))
        s = RoleState(
            q=np.array([jp.get(n, 0.0) for n in names]),
            dq=np.array([jv.get(n, 0.0) for n in names]),
            imu_quat=z["pelvis_quat"][i],
            gyro=z["pelvis_angvel"][i],
        )
        obs = b.build_phase(s, z["prev_action"][i], z["command"][i], float(z["gait_phase"][i]))
        worst = max(worst, float(np.abs(obs - z["obs"][i]).max()))
    return {
        "golden": str(path),
        "samples": int(z["obs"].shape[0]),
        "golden_interface_sha256_16": str(z["interface_sha256_16"][0]),
        "max_obs_diff": worst,
        "within_1e-5": worst <= 1e-5,
    }


def verify_portable(policy: pathlib.Path) -> dict:
    r = subprocess.run(
        [sys.executable, str(VERIFY), str(policy), "--creature", CREATURE, "--verify-sidecar", "--require-portable"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {"exit": r.returncode, "output": [ln[:400] for ln in (r.stdout + r.stderr).strip().splitlines()[-8:]]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Drive the UNITE R1 on this app's hill with an unchanged brain")
    ap.add_argument("--policy", required=True, type=pathlib.Path)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--replay", type=pathlib.Path, help="trace.npz recorded by another app")
    ap.add_argument("--json", type=pathlib.Path)
    a = ap.parse_args()
    contract = load_contract()
    brain = Brain(a.policy.resolve(), contract)
    res = {
        "app": "PoHillKing",
        "runtime": "Training/koth/r1_guest.py (RoleObs, RoleActionMap, Brain) + mujoco + onnxruntime CPU",
        "contract": str(CREATURE_DIR / "contract.json"),
        "policy": str(a.policy),
        "policy_sha256": brain.sha256,
        "trained_for": brain.trained_for,
        "foreign": brain.foreign,
        "gait_period_s": brain.gait_period_s,
        "r14": brain.r14(contract),
        "golden_parity": golden_parity(contract),
    }
    if brain.problems:
        print("REFUSED (R14): policy incompatible")
        for p in brain.problems:
            print(f"  - {p}")
        res["run"] = "not run: brain refused (R14)"
    else:
        res.update(run(brain, contract, a.seconds))
    if a.replay:
        res["replay"] = replay(brain, contract, a.replay)
    res["verify_portable"] = verify_portable(a.policy)
    print(json.dumps(res, indent=2))
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    ok = (
        res["r14"]["verdict"] == "accepted"
        and res.get("falls") == 0
        and res.get("replay", {}).get("identical_to_1e-5", True)
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
