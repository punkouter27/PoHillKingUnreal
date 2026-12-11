# AGENTS.md — PoHillKingUnreal

For UNITE model and brain work, follow `../PoPunkouterSoftware/docs/unite/docs/AGENTS-SECTION.md`.
Full commands, house rules, and UNITE v3 specs live in [`docs/AGENTS_REFERENCE.md`](docs/AGENTS_REFERENCE.md).

PoHillKing rebuilt in Unreal Engine 5.8: eight Unitree R1 A5s (`R1-01`…`R1-08`) fight for a mountain summit above a
rising sea using MuJoCo 4.1.0 via URLab and one shared UNITE brain (NNE, ONNX Runtime CPU). Docs: `docs/PRD.md`,
`docs/SPEC.md`, `tasks/plan.md`, `tasks/todo.md`. Frozen Unity reference snapshot: `reference/PoHillKing/` (read-only,
never built or imported).

## Core rules

- **All training lives in `PoPunkouterSoftware`.** This repo never trains, retrains, edits, or promotes brains; it only
  loads finished UNITE brains from `unite/brains/` (`tools/fetch_brain.py`) and enforces `agents/registry.json` +
  `HillPolicy` hash/portability gates.
- **`master` only.** Do not commit, push, run >15 min training, or use cloud resources unless explicitly asked.
- **No shared code between repos.** Deployed UNITE models/brains live in `unite/models/<id>/` and `unite/brains/<brain>/` (copied by PoPunkouterSoftware Step 6 only, R26/R27); never hand-edit copies or import UNITE code. Pin `contracts.lock.json` via `tools/contract.py --pin`.
- **UNITE v3 contract:** 131 obs → 28 actions, role-ordered (`tools/contract.py` / `HillContract.gen.h`), no graph normalisation, no Chaos on robots. Never command the physical R1 (use `PoRobotTrain`).
- **Evidence & agent rules:** Cite `file:line` or command output (`PASS`/`FAIL`/`N/A`/`NOT VERIFIED`). Only run tests related to recently changed functionality — never run ALL tests. Always ask 3 follow-up questions on the work just done. Any answer over 100 words must include a simple TL;DR of 20 words or less.

## Quick verify

```powershell
uv run -q --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5 python tools/contract.py --check
uv run -q --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5 --with pytest==9.2.0 python -m pytest <changed> -q
```
