# 2026-12-01 — Plugins, Features (20 Items) & MuJoCo Warp v4 Upgrade

## Policy Impact Assessment

Per `AGENTS.md` §1.3.1, policy impact is classified before code changes:

| Change Area | Policies Affected | Notes & Mitigation |
|---|---|---|
| Python `mujoco==4.1.0` + `mujoco-warp==4.1.0` | Training-side simulation parity | Unity runtime stays on `3.15.0` temporarily (logged in `AGENTS.md` Deliberate Deviations). Existing shipped `.onnx` brains are untouched; any new brain trained on 4.1.0 must pass `RunObsDump` / `PolicyParityProbe` before shipping to 3.15.0 or wait for Unity 4.1.0 binaries. |
| Opt-in Hill-type Muscle / Fatigue Actuators (Item 8) | None by default (`--muscle` opt-in) | Default MJCF generation keeps PD servos unchanged so all shipped brains remain valid. Enabling `--muscle` alters body physics and requires retraining the affected body's policies. |
| Warp GPU Reward Kernels, GPU Replay Profiler, AMP Style Hook, ONNX Parity Harness (Items 4, 6, 15, 16) | None (frozen obs/action contract) | Additive training/eval utilities only. Observation layout, joint order, and action map remain frozen. |
| Unity Rendering, Sea, VFX, Crowd, Spatial/Procedural Audio, FMOD Adapter, External Bio/Commentary Client, Telemetry/Replay Sink (Items 1–3, 5, 11–13, 17, 20) | None (presentation & telemetry only) | All sit outside policy inference and physics stepping; no retraining required. |
| Unity Native Biomechanics Telemetry, ZMP/Capture-Point Analyzer, Multi-Policy Warm-Pool Scheduler (Items 7, 9, 14) | None (read-only telemetry / scheduler wrapper) | Read-only `mjData` queries and existing `IPolicyWorker` scheduling; no observation or physics mutation. |
| Cross-Language Contract Validator, Collision Audit Engine, Blender/glTFast Rig Manifest (Items 10, 18, 19) | None (offline verification & asset pipeline) | Enforces parity between `Training/config/` and Unity `Assets/_Project/Data/Resources/`. |

## Regression Scenarios
1. `pytest` CPU suite (`test_physics_bodies.py`, `test_rewards.py`, `test_r1_guest.py`, plus new tests for Warp kernels, ZMP parity, muscle opt-in, contract validation, collision audit, ONNX parity, and replay bundles) passes on `mujoco==4.1.0` / `mujoco-warp==4.1.0`.
2. `ruff check .` and `ruff format --check .` pass with zero errors.
3. Unity C# scripts compile cleanly under `PoKingHill.asmdef` with zero warnings and preserve WebGL2 / Desktop / Android compatibility.
