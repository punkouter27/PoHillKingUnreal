"""The lock pins UNITE v3 and the generated header agrees with it (R26, R17)."""

import json

import mujoco
import pytest

import contract


def test_lock_is_v3_and_mujoco_4_1():
    lock = contract.read_lock()
    e = contract.lock_entry()
    assert lock["contract_version"] == 3
    assert e["mujoco"] == "4.1.0" == mujoco.__version__
    assert e["archetype"] == "humanoid" and e["hardware"] is True
    assert e["interface_sha256"].startswith(e["interface_sha256_16"])


def test_contract_check_is_clean():
    assert contract.check() == []


def test_header_carries_the_lock():
    h = contract.HEADER_PATH.read_text(encoding="utf-8")
    e = contract.lock_entry()
    assert contract.header_hashes(h) == {k: e[k] for k in ("interface_sha256", "morphology_sha256", "physics_sha256")}
    assert "MuJoCoVersionHeader = 4001000;" in h and "ContractMajor = 3;" in h


@pytest.mark.unite
def test_interface_shape(iface):
    assert (iface.n_obs, iface.n_action, iface.n_roles) == (131, 28, 28)
    assert sum(sz for _st, sz, _sc in iface.slots.values()) == 131
    assert iface.control_dt == pytest.approx(0.02) and iface.timestep == pytest.approx(0.005)
    assert iface.termination["fall_height_frac"] == pytest.approx(0.55)
    assert iface.termination["fall_upright_min"] == pytest.approx(0.3)


@pytest.mark.unite
def test_derived_hashes_catch_a_hand_edit():
    c = json.loads((contract.creature_dir() / "contract.json").read_text(encoding="utf-8"))
    c["action"]["clip"] = [-9.0, 9.0]
    errs = contract.contract_errors(c, contract.lock_entry())
    assert any("interface_sha256" in e and "hand-edited" in e for e in errs)


@pytest.mark.unite
def test_envelope_pinned(envelope):
    assert envelope["envelope_version"] == contract.read_lock()["envelope"]["version"]
