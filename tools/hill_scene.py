"""The 8-R1 summit for Unreal: data/assets/summit.xml with its R1 replaced by 8 prefixed copies (r01_ ... r08_).

    uv run --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5 python tools/hill_scene.py

An MJCF <include> cannot mount the same creature twice (names clash), so this uses MuJoCo's MjSpec attach with a
prefix, the spec-level form of the R3 mount. The creature body comes unchanged from UNITE's creature.xml. The host
(summit.xml) supplies the compiler settings, the contract's <option> and the "floor" geom.

Robots stand on a ring of radius world.json summit.start_ring_radius_m, evenly spaced, each facing the centre.

Writes (untracked, under Saved/, never into UNITE):
  Saved/PoHillKing/mjcf/summit8.xml   flat MJCF URLab imports
  Saved/PoHillKing/mjcf/meshes/*.STL  the creature meshes it references
It then checks that the result compiles to exactly N x the single-R1 creature (bodies, dofs, actuators, mass) and that
the option block equals the contract's.
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import contract as C  # noqa: E402

WORLD = json.loads((ROOT / "world.json").read_text(encoding="utf-8"))
SCENE = ROOT / WORLD["scene"]
OUT_DIR = ROOT / "Saved" / "PoHillKing" / "mjcf"
OUT = OUT_DIR / "summit8.xml"


def prefix(i: int) -> str:
    return f"r{i + 1:02d}_"


def start_poses(n: int | None = None, radius: float | None = None) -> list[tuple[str, float, float, float]]:
    """(prefix, x, y, yaw) per robot: evenly round the start ring, each facing the centre."""
    n = n or int(WORLD["summit"]["robots"])
    radius = radius if radius is not None else float(WORLD["summit"]["start_ring_radius_m"])
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        out.append((prefix(i), radius * math.cos(a), radius * math.sin(a), a + math.pi))
    return out


def yaw_quat(yaw: float) -> list[float]:
    return [math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)]


def build(n: int | None = None, write: bool = True) -> mujoco.MjModel:
    iface = C.interface()
    creature = C.creature_dir() / "creature.xml"
    host = mujoco.MjSpec.from_file(str(SCENE.resolve()))
    single = host.compile()

    # drop the single R1 and everything of the scene that names it (keyframe, imu sensor)
    host.delete(host.body(iface.root_body))
    for k in list(host.keys):
        host.delete(k)
    for s in list(host.sensors):
        host.delete(s)

    poses = start_poses(n)
    for p, x, y, yaw in poses:
        child = mujoco.MjSpec.from_file(str(creature))
        frame = host.worldbody.add_frame(pos=[x, y, 0.0], quat=yaw_quat(yaw))
        frame.attach_body(child.body(iface.root_body), p, "")
    m = host.compile()

    k = len(poses)
    assert m.nu == k * single.nu, (m.nu, single.nu)
    assert m.nv == k * single.nv and m.nq == k * single.nq
    assert m.nbody == 1 + k * (single.nbody - 1)
    assert abs(float(np.sum(m.body_mass)) - k * float(np.sum(single.body_mass))) < 1e-9
    for name in iface.option:
        got = np.asarray(getattr(m.opt, name), dtype=float)
        assert np.allclose(got, np.asarray(iface.option[name], dtype=float)), name

    home = []
    for _p, x, y, yaw in poses:
        q = list(single.key_qpos[0])
        q[0], q[1] = x, y
        q[3:7] = yaw_quat(yaw)
        home += q
    host.add_key(name="home", qpos=home)

    if not write:
        return host.compile()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    meshes = OUT_DIR / "meshes"
    meshes.mkdir(exist_ok=True)
    for mesh in host.meshes:
        if not mesh.file:  # the summit skirt is inline vertices
            continue
        src = creature.parent / mesh.file
        shutil.copy2(src, meshes / Path(mesh.file).name)
        mesh.file = (meshes / Path(mesh.file).name).resolve().as_posix()
    host.meshdir = ""
    xml = host.to_xml().replace(meshes.resolve().as_posix() + "/", "meshes/")
    OUT.write_text(xml, encoding="utf-8")
    check = mujoco.MjModel.from_xml_path(str(OUT.resolve()))
    assert check.nu == m.nu and check.nq == m.nq and check.nkey == 1
    print(
        f"wrote {OUT.relative_to(ROOT).as_posix()}: {k} x {iface.creature}, nq {check.nq}, nu {check.nu}, "
        f"mass {float(np.sum(check.body_mass)):.3f} kg"
    )
    return check


if __name__ == "__main__":
    build()
