# PoHillKingUnreal — todo

The working checklist for [`plan.md`](plan.md). Tick a box only with evidence: a command and its output, a
screenshot, or `file:line`.

## Gate
- [x] PRD approved, Q1 (no temperaments) and Q2 (latest UNITE, v3.0) answered (owner, 2026-12-02)
- [x] SPEC.md + plan.md approved (owner, 2026-12-02; plus "upgrade everything to 4.1")

## S0 — skeleton, pins, URLab 4.1.0
- [x] `setup_urlab.ps1` + `Plugins/urlab_hill.patch` (13 commits; MuJoCo gitlink → 4.1.0 `86d5b44`; solmix migration); asserts `mjVERSION_HEADER 4001000`
- [x] `.uproject`, modules, `Config/*.ini` — [ ] `L_Summit` map (created by the editor script in S1)
- [x] `tools/contract.py --pin/--check` → `contracts.lock.json` (v3, `7473551f…`, envelope v3), `HillContract.gen.h`
- [x] `world.json` (WORLD INSIDE ENVELOPE), `data/assets/summit.xml`, `tools/hill_scene.py` → `Saved/PoHillKing/mjcf/summit8.xml` (8 × R1, 232 kg)
- [x] `tests/test_contract.py`, `tests/test_world.py` (13 passed; ruff clean)
- [x] AGENTS.md, CLAUDE.md, README.md, .gitignore, .gitattributes, pyproject.toml
- [x] Verify: editor build Succeeded (0 errors); headless launch logs `MuJoCo 4.1.0 (mj_version 4001000), UNITE v3 unitree_r1_a5 interface 7473551f7baef194`; `contract.py --check` OK; pytest 13 passed

## S1 — one R1 on the summit
- [x] HillConvert + round-trip test (`Hill.Convert.RoundTrip` PASS)
- [x] HillRoleObs + `tools/golden_export.py` + golden parity test (`Hill.RoleObs.Golden` PASS: max error 2.98e-07 over 100 v3 states)
- [x] HillPolicy (NNE CPU, R14 hashes, R41 portable, R46 major, release/TEST gate) + `Hill.Policy.Gate` PASS, `Hill.Sha256.Vectors` PASS — [ ] live NNE load of the dev brain (needs HillSim)
- [ ] HillSim (1 robot, fixed 5/20 ms, R15 write-back) + proxy parity test
- [ ] `SK_unitree_r1_a5_Proxy` from UNITE `skin.glb`
- [x] `tools/fetch_brain.py` (fetch + `--check` guard; refuses v1/4.0.0 brains), `agents/registry.json` — **empty**: on 2026-12-02 GitHub's UNITE v3 changed the R1 interface to `baa53c0e` (morphology_desc replaces the one-hot, owner chose GitHub's contract), so `r1_walk_v1_it3300` (interface `7473551f`) is refused and was removed; it stays as evidence in PoPunkouterSoftware `behaviour_runs/r1_walk_v1`
- [ ] TEST banner, scripted command sequence (pure sim, no human control — owner 2026-12-02), `/diag` minimum
- [ ] Zero-alloc tick test
- [ ] Verify: `verify_all.ps1 -Unreal`, screenshot

## S2 — FFA playable
- [ ] 8 prefixed R1s, start ring, seeded reset
- [ ] HillRules (state machines, port of `reference/PoHillKing/training/koth/rules.py`) + table tests
- [ ] HillCoach + tests
- [ ] Knock-out: tumble 2 s then park; fallen = limp obstacle
- [ ] Visual sea timer, results screen, speed 0.5/1/2/4×
- [ ] Determinism test 1× vs 4×
- [ ] Perf log; grey out 4× if needed
- [ ] Falls/min: coach vs fixed command

## S3 — tournaments + Elo
- [ ] HillElo + tests
- [ ] HillTournament (single 7, double 14/15, seeding, tie-breaks) + tests
- [ ] HillStore (atomic JSON, reset) + tests
- [ ] Setup UI, bracket grid, history, ladder
- [ ] Headless tournament self-tests + restart persistence check

## S4 — arena art + liveries
- [ ] `Scripts/blender/build_arena.py` (headless Blender 5.2)
- [ ] Bring over or upscale Unity Mountain textures (`reference/PoHillKing/art/mountain/`); `import_art.py`, `build_materials.py`
- [ ] Lumen, sky atmosphere, clouds, fog, Water sea, Nanite rocks, banners
- [ ] 8 liveries + numbers + colour-safe patterns; ΔE test
- [ ] `fingerprint.py --check` unchanged; Unity vs Unreal screenshots

## S5 — sound
- [ ] MetaSounds: servo, footsteps (concrete/rock), impacts, fall, edge, splash
- [ ] Crowd bed + swells (upset, last two, win)
- [ ] `build_announcer.ps1` (SAPI → WAV)
- [ ] Volume sliders (persisted); `Content/Audio/LICENSES.md` + test
- [ ] Audio-event tests; 30 s capture check

## S6 — camera, HUD, demo, diag
- [ ] Intro crane + robot cards (≤ 7.5 s, skippable)
- [ ] Auto-director + hero shot
- [ ] Home corners, `/diag` panel, TEST banner
- [ ] Attention state machine + demo camera cycle
- [ ] 1600×900 and 450×800 layouts; 10-minute demo soak

## B1 — R1 walk brain (PoPunkouterSoftware)
- [x] Ask the owner: commit today's UNITE terrain/NJMAX changes? (committed `c571fb8`)
- [x] Add job `r1_walk` to `unite_pipelines.json` (consumers PoHillKingUnreal, PoBoxUnreal)
- [x] 10-minute dev chunk → `runs/r1_walk_hill_dev1` (160 iters, 15.7M steps; 0 falls/min nominal/friction/payload/motor/noise, 0.3 rough, 48 slope; vel err ~0.42; `verify_policy --check --write --require-card` exit 0, portable False)
- [x] Owner OK for the long run → pipeline until portable or plateau: `r1_walk_v1` hit the 3300-iter cap at 9/10 corners (push 1.8 falls/min > 1.0, 0.6 joint-limit hits/min > 0); owner chose: use it as the TEST brain
- [ ] **Retrain r1_walk under interface `baa53c0e`**: running as `r1_walk_v2` (owner "fix all", 2026-12-02; fine-tuned from `runs/r1_walk_v1`), then fetch it here
- [ ] Push-focused training until portable (needs owner OK)
- [ ] Owner approval pending: one end-to-end hill brain — drafted in [`docs/AMENDMENT-01-hill-brain.md`](../docs/AMENDMENT-01-hill-brain.md) (4 questions in §6)
- [ ] `verify_policy.py … --check --write --require-card` on every .onnx; `--require-portable`
- [ ] Publish (R44) + run report (R45)

## B2 — viewer
- [ ] Release brain plays in `/global/unite/live`; screenshot

## S7 — acceptance
- [ ] `Scripts/accept_brain.ps1` (one JSON verdict); corrupt-copy refusal
- [ ] Release brain accepted unchanged in this game
- [ ] PoRobotTrain `play.py --realistic` run (ask before any PoRobotTrain change)

## S8 — release
- [ ] `docs/ROADMAP.md` with evidence per P0 story
- [ ] Robot checklist page (links PoRobotTrain path)
- [ ] Packaged Windows build, one round played
