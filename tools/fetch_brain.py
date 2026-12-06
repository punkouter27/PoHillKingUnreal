"""Bring one UNITE brain into this repo UNCHANGED and register it (PRD rule 1, UNITE R10/R22/R41).

    uv run --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5 python tools/fetch_brain.py \\
        <run dir or policy.onnx> --name r1_walk_hill_dev1
    ... tools/fetch_brain.py --check     # every registered brain: files present, hashes match, sidecar fits the lock

It copies the .onnx, its sidecar, its training card and train_log.csv byte for byte into unite/brains/<name>/ as
<name>.onnx / <name>.json / <name>.training.json / train_log.csv. Renaming the files does not change the policy bytes,
the policy_sha256 or the training_card_sha256 the sidecar records. It then adds a row to agents/registry.json.
A brain trained in UNITE is FOREIGN here (app "UNITE"), so the game loads it only if it is portable, or with -HillTest.

It refuses when:
  - the sidecar does not match the lock (creature, contract major, the three hashes, mujoco, shape, R14/R46);
  - the bytes no longer match the sidecar.
It never edits a brain to make it fit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract  # noqa: E402

MODELS = contract.ROOT / "unite" / "brains"
REGISTRY = contract.ROOT / "agents" / "registry.json"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sidecar_problems(onnx: Path, sidecar: dict, card: Path) -> list[str]:
    e = contract.lock_entry()
    lock = contract.read_lock()
    P = []
    if sidecar.get("creature") != contract.CREATURE:
        P.append(f"creature {sidecar.get('creature')} != {contract.CREATURE}")
    if int(sidecar.get("contract_version", 1)) != lock["contract_version"]:
        P.append(f"brain is UNITE v{sidecar.get('contract_version', 1)}, the lock is v{lock['contract_version']} (R46)")
    for k in ("interface_sha256", "morphology_sha256", "physics_sha256", "mujoco"):
        if sidecar.get(k) != e[k]:
            P.append(f"{k}: sidecar {str(sidecar.get(k))[:16]} != lock {e[k][:16]}")
    if (sidecar.get("n_obs"), sidecar.get("n_action")) != (131, 28):
        P.append(f"shape {sidecar.get('n_obs')} -> {sidecar.get('n_action')} is not 131 -> 28")
    if sidecar.get("policy_sha256") != sha256_file(onnx):
        P.append("policy_sha256 does not match the .onnx bytes")
    card_sha = sidecar.get("training_card_sha256")
    if card_sha and (not card.is_file() or sha256_file(card) != card_sha):
        P.append("training card missing or changed since the sidecar was written")
    return P


def load_registry() -> dict:
    if REGISTRY.is_file():
        return json.loads(REGISTRY.read_text(encoding="utf-8"))
    return {
        "_comment": (
            "Every .onnx in this repo (UNITE R22, R23). The Unreal loader treats a brain as OWN only if its "
            "policy_sha256 is listed here with app PoHillKingUnreal; UNITE-trained brains are foreign (app UNITE) "
            "and load only if portable, or in -HillTest mode (PRD rule 3)."
        ),
        "app": "PoHillKingUnreal",
        "policies": [],
    }


def fetch(src: Path, name: str) -> int:
    onnx = src / "policy.onnx" if src.is_dir() else src
    base = onnx.with_suffix("")
    sidecar_p, card_p = onnx.with_suffix(".json"), Path(str(base) + ".training.json")
    log_p = onnx.parent / "train_log.csv"
    for p in (onnx, sidecar_p, card_p, log_p):
        if not p.is_file():
            print(f"REFUSED: missing {p} (R10/R39: .onnx, sidecar, card and train_log.csv travel together)")
            return 1
    sidecar = json.loads(sidecar_p.read_text(encoding="utf-8"))
    P = sidecar_problems(onnx, sidecar, card_p)
    if P:
        print("REFUSED:\n  - " + "\n  - ".join(P))
        return 1
    dst = MODELS / name
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(onnx, dst / f"{name}.onnx")
    shutil.copyfile(sidecar_p, dst / f"{name}.json")
    shutil.copyfile(card_p, dst / f"{name}.training.json")
    shutil.copyfile(log_p, dst / "train_log.csv")
    card = json.loads(card_p.read_text(encoding="utf-8"))
    reg = load_registry()
    reg["policies"] = [r for r in reg["policies"] if r["name"] != name]
    reg["policies"].append(
        {
            "name": name,
            "path": f"unite/brains/{name}/{name}.onnx",
            "app": sidecar.get("app") or card.get("app") or "UNITE",
            "creature": contract.CREATURE,
            "skill": sidecar.get("skill") or card.get("skill", {}).get("name"),
            "tier": card.get("tier"),
            "contract_version": int(sidecar.get("contract_version", 1)),
            "n_obs": 131,
            "n_action": 28,
            "interface_sha256_16": sidecar["interface_sha256"][:16],
            "policy_sha256": sidecar["policy_sha256"],
            "status": "release" if sidecar.get("portable") else "dev",
            "portable": bool(sidecar.get("portable")),
            "robot_ready": bool(sidecar.get("robot_ready")),
            "source": str(onnx.resolve()),
            "note": "fetched unchanged by tools/fetch_brain.py"
            + ("" if sidecar.get("portable") else "; not portable: TEST mode only (-HillTest), never rated"),
        }
    )
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8", newline="\n")
    sha16, tier, portable = sidecar["policy_sha256"][:16], card.get("tier"), sidecar.get("portable")
    print(f"fetched {name}: policy {sha16}, tier {tier}, portable {portable}")
    return 0


def check() -> int:
    reg = load_registry()
    bad = 0
    for r in reg["policies"]:
        onnx = contract.ROOT / r["path"]
        sc = onnx.with_suffix(".json")
        if not (onnx.is_file() and sc.is_file()):
            print(f"FAIL {r['name']}: files missing")
            bad += 1
            continue
        sidecar = json.loads(sc.read_text(encoding="utf-8"))
        P = sidecar_problems(onnx, sidecar, onnx.with_name(onnx.stem + ".training.json"))
        if sidecar["policy_sha256"] != r["policy_sha256"]:
            P.append("registry policy_sha256 != sidecar")
        if not (onnx.parent / "train_log.csv").is_file():
            P.append("train_log.csv missing")
        print(("FAIL " if P else "OK   ") + r["name"] + ("" if not P else ": " + "; ".join(P)))
        bad += bool(P)
    registered = {(contract.ROOT / r["path"]).resolve() for r in reg["policies"]}
    unregistered = {p.resolve() for p in MODELS.rglob("*.onnx")} - registered
    for p in sorted(unregistered):
        print(f"FAIL {p.relative_to(contract.ROOT).as_posix()}: not in agents/registry.json (R22)")
        bad += 1
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", nargs="?", type=Path, help="a UNITE run folder or its policy.onnx")
    ap.add_argument("--name", help="the brain's name in this repo")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.check or not a.src:
        return check()
    if not a.name:
        ap.error("--name is required with a source")
    return fetch(a.src, a.name)


if __name__ == "__main__":
    sys.exit(main())
