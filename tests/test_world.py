"""R18/R37: world.json is inside the envelope and records what data/assets/summit.xml compiles to; the 8-robot
staged scene is exactly 8 x the creature with the contract's option block (SPEC §2.2)."""

import json
import math
import subprocess
import sys

import mujoco
import numpy as np
import pytest

import contract
import hill_scene

WORLD = json.loads((contract.ROOT / "world.json").read_text(encoding="utf-8"))
SCENE = contract.ROOT / WORLD["scene"]
G = mujoco.mjtObj.mjOBJ_GEOM


def test_world_json_fields():
    assert WORLD["condim"] == 3 and WORLD["gravity"] == [0.0, 0.0, -9.81] and WORLD["control_dt"] == 0.02
    assert WORLD["creatures"] == [contract.CREATURE]
    s = WORLD["summit"]
    assert s["rim_radius_m"] < s["edge_line_radius_m"] < s["platform_radius_m"]
    assert s["edge_line_radius_m"] == pytest.approx(s["rim_radius_m"] + 0.15)  # PRD B1


@pytest.mark.unite
def test_check_training_world():
    tool = contract.unite_dir() / "tools" / "check_training.py"
    p = subprocess.run(
        [sys.executable, str(tool), "world", str(contract.ROOT / "world.json")], capture_output=True, text=True
    )
    assert p.returncode == 0 and "WORLD INSIDE ENVELOPE" in p.stdout, p.stdout + p.stderr


@pytest.fixture(scope="module")
def single():
    return mujoco.MjModel.from_xml_path(str(SCENE.resolve()))


@pytest.mark.unite
def test_scene_option_is_the_contract(single, iface):
    o = iface.option
    for k in ("timestep", "integrator", "cone", "solver", "jacobian", "iterations", "ls_iterations", "impratio"):
        assert getattr(single.opt, k) == pytest.approx(o[k]), k
    assert single.opt.tolerance == pytest.approx(o["tolerance"])
    for k in ("gravity", "o_solref", "o_solimp", "o_friction"):
        assert np.allclose(getattr(single.opt, k), o[k]), k


@pytest.mark.unite
def test_every_host_geom_matches_world_contact(single):
    c = WORLD["contact"]["floor"]
    for name in ("floor", "skirt", "seabed"):
        g = mujoco.mj_name2id(single, G, name)
        assert g >= 0, name
        assert int(single.geom_priority[g]) == c["priority"] and int(single.geom_condim[g]) == c["condim"]
        assert np.allclose(single.geom_friction[g], c["friction"]) and np.allclose(single.geom_solref[g], c["solref"])
        assert np.allclose(single.geom_solimp[g], c["solimp"])
    fl = mujoco.mj_name2id(single, G, "floor")
    assert single.geom_friction[fl][0] == WORLD["floor_friction"]
    assert single.geom_size[fl][0] == pytest.approx(WORLD["summit"]["platform_radius_m"])
    assert single.geom_pos[fl][2] + single.geom_size[fl][1] == pytest.approx(0.0)  # top of the platform is z = 0


@pytest.mark.unite
def test_skirt_is_27_degrees_and_below_the_top():
    spec = mujoco.MjSpec.from_file(str(SCENE.resolve()))
    v = np.asarray(spec.mesh("skirt").uservert, dtype=float).reshape(-1, 3)  # as authored, before compile re-centres it
    r = np.hypot(v[:, 0], v[:, 1])
    top, bot = v[:, 2].max(), v[:, 2].min()
    assert -0.05 < top < 0.0  # just under the platform top, so the flat disc is the only ground while a robot is in
    r_top, r_bot = r[v[:, 2] > top - 1e-6].mean(), r[v[:, 2] < bot + 1e-6].mean()
    assert r_top == pytest.approx(WORLD["summit"]["platform_radius_m"], abs=0.01)
    slope = math.degrees(math.atan2(top - bot, r_bot - r_top))
    assert slope == pytest.approx(WORLD["summit"]["skirt_slope_deg"], abs=0.5)


@pytest.mark.unite
def test_flat_summit_robots_stand_on_condim_3(single):
    d = mujoco.MjData(single)
    mujoco.mj_resetDataKeyframe(single, d, 0)
    for _ in range(50):
        mujoco.mj_step(single, d)
    assert d.ncon > 0
    root = mujoco.mj_name2id(single, mujoco.mjtObj.mjOBJ_BODY, "pelvis")
    for i in range(d.ncon):
        c = d.contact[i]
        if any(single.body_rootid[single.geom_bodyid[g]] != root for g in (c.geom1, c.geom2)):
            assert c.dim == 3


@pytest.mark.unite
def test_eight_robot_scene():
    m = hill_scene.build(write=False)

    free = [j for j in range(m.njnt) if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_FREE]
    assert len(free) == 8
    names = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, j) for j in free]
    assert [n[:4] for n in names] == [f"r{i:02d}_" for i in range(1, 9)]
    q = m.key_qpos[0].reshape(8, -1)
    r = np.hypot(q[:, 0], q[:, 1])
    assert np.allclose(r, WORLD["summit"]["start_ring_radius_m"])
    assert r.max() < WORLD["summit"]["edge_line_radius_m"]
    # each robot faces the centre: heading (from the quaternion yaw) points at -position
    yaw = 2 * np.arctan2(q[:, 6], q[:, 3])
    to_centre = np.arctan2(-q[:, 1], -q[:, 0])
    assert np.allclose(np.angle(np.exp(1j * (yaw - to_centre))), 0.0, atol=1e-9)
