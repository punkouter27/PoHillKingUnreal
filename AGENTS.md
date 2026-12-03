# AGENTS.md — PoHillKingUnreal

For UNITE model and brain work, follow the shared guidance in `../PoPunkouterSoftware/docs/unite/docs/AGENTS-SECTION.md`.

PoHillKing rebuilt in Unreal Engine 5.8. Eight numbered Unitree R1 A5s (R1-01 … R1-08) fight for a mountain summit
above a rising sea. Physics is MuJoCo 4.1.0 through URLab. Every robot runs the same portable UNITE brain (NNE, ONNX
Runtime CPU), and a game-side coach only chooses its velocity command. Product: `docs/PRD.md`. Blueprint:
`docs/SPEC.md`. Work: `tasks/plan.md`, `tasks/todo.md`. The Unity PoHillKing original is kept only as a frozen snapshot in `reference/PoHillKing/` (read, never built or imported; see its README).

## All training starts and ends in PoPunkouterSoftware (owner rule 2026-12-03)
- Every training run, for every creature and app, starts and ends in PoPunkouterSoftware. Start it from the site's
  training wizard (`/global/training`, Step 3) or from PoPunkouterSoftware's own tools, which register the run with the
  site. A run the site does not list does not count.
- The PoPunkouterSoftware site is the owner's one place to review every model and trained behaviour: training status
  (Step 4), finished behaviours and their evaluation (Step 5), export (Step 6).
- This repo never trains. It only receives finished brains (the brain store, or Step 6 export) and loads them; it
  never retrains, edits or promotes one. Need a new or better behaviour? Train it in PoPunkouterSoftware.

## House rules

- **master only.** Do not commit, push, start training longer than 15 minutes, or use cloud resources without an
  explicit ask from the owner.
- **Repos share no code.** UNITE is *read* at `../PoPunkouterSoftware/docs/unite` (never copied, never imported). Its
  tools are only shelled out to. URLab is vendored by `Scripts/setup_urlab.ps1` (upstream `efbc5e2` +
  `Plugins/urlab_hill.patch`, MuJoCo 4.1.0).
- **Brains are trained only in PoPunkouterSoftware** (`docs/unite/tools/unite_train.py`, driven by
  `scripts/global/unite_pipeline.py`). This repo only loads them, unchanged.
- **UNITE v3** is pinned in `contracts.lock.json`. Re-pin only with a deliberate `tools/contract.py --pin`, never by
  hand.
- **Evidence for every claim**: `file:line`, or a command and its output. PASS / FAIL / N/A / NOT VERIFIED. Flaky is
  FAIL.
- **Screenshots** come from the engine render or a window-only capture, never a desktop grab. They go in
  `SCREENSHOTS/`.
- **Home corners** (fleet rule): title upper-left, settings gear upper-right, version `YYMMDD` lower-right. `/diag` is
  the in-game status panel (Tab / F1).
- **The physical robot**: this app never sends a command to the robot and never copies an `.onnx` onto it. A brain
  reaches the R1 only through PoRobotTrain's deploy gate (R43).

## Commands

```powershell
$py = @('run','-q','--no-project','--python','3.12','--with','mujoco==4.1.0','--with','numpy==2.5.5','python')
uv @py tools/contract.py --check        # lock + generated header vs UNITE v3 (exit 1 when stale)
uv @py tools/hill_scene.py              # stage the 8-R1 summit MJCF for URLab under Saved/
uv @py ../PoPunkouterSoftware/docs/unite/tools/check_training.py world world.json
uv run -q --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5 --with pytest==9.2.0 python -m pytest -q
powershell -File Scripts/setup_urlab.ps1   # vendor + build URLab on MuJoCo 4.1.0 (first time, or after a patch change)
& "C:\Program Files\Epic Games\UE_5.8\Engine\Build\BatchFiles\Build.bat" PoHillKingUnrealEditor Win64 Development "-Project=$PWD\PoHillKingUnreal.uproject" -WaitMutex
```

## Cross-app agent format (UNITE v3)

- **One interface:** 131 observations → 28 actions, role-ordered. Numbers come from `tools/contract.py` and the
  header it generates, `Source/PoHillKingUnreal/HillContract.gen.h`, never from a literal.
- **The 131-float builder is reimplemented here** and must match UNITE's `golden_role_obs.npz` to 1e-5.
- **No normalisation in the graph** (R9).
- **Portable is earned** (R35–R43): only `release`/`robot` cards that pass all 10 eval corners are `portable: true`.
  A foreign brain loads only if portable. A dev brain runs only with `-HillTest` (red TEST banner, no Elo).
- **Every `.onnx`** has its sidecar, card and `train_log.csv`, has passed
  `verify_policy.py <onnx> --creature unitree_r1_a5 --check --write --require-card`, and is listed in
  `agents/registry.json`.
- **Rendering** (R29–R34): MuJoCo body transforms go onto the sim proxy `SK_unitree_r1_a5_Proxy`. No Chaos on robots.
