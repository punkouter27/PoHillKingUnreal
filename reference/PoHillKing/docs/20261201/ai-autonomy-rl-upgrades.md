# AI, Autonomy, and RL Systems Upgrades (2026-12-01)

## Policy Impact Statement
- **Shipped policies:** None affected. All shipped ONNX brains retain exact observation/action layouts and identical statistical-gate behavior (`MatchDirector.statsRounds > 0` bypasses tactical targeting, episodic memory, deterministic strikes, and cohort staggering).
- **Training pipeline:** `Training/koth/curriculum.py` adds optional compound promotion gates (`extra_gates`), configurable `anchor_share`, and `domain_rand` stage overrides. Existing `ladder()` and JSON curriculum specs remain backwards-compatible; new gates apply to future training runs only.

## Changes Implemented
1. **Deterministic Tactical AI (`Assets/_Project/Core/Scripts/Brain/TacticalEvaluator.cs`)**
   - `SpatialRingGrid`: zero-allocation 16-sector x 3-ring polar crowd-density & momentum map.
   - `PredictRingOut`: 4-step analytical 0.4 s kinematic rollout with dome slope acceleration.
   - `FighterMemoryRing`: fixed-capacity (`N = 16`) per-fighter episodic memory ring for retaliation weighting and stalemate detection.
   - `ScoreTargetUtility`, `PlanGoalMode`, `ApplyEdgeAvoidance`, and `ChooseStrikeDeterministic` (replaces unseeded `Random.value` in `MatchDirector.Shoves.cs`).
2. **Staggered Multi-Frame Policy Batching & Safety Guards (`PolicyBatcher.cs`, `PolicyRunner.cs`)**
   - Added `PolicyBatcher.staggerCohorts` (`ApplyCohortOffsets`) to distribute 8-16 fighter inference across `decimation` phase cohorts on CPU/WASM (disabled during stats gates).
   - Added `PolicyRunner.ValidatePolicyContract()` for boot-time/test-time schema validation (obsDim, joint count, timing, fatigue tail).
   - Added `PolicyRunner.ApplySafeFallFallback()` zero-allocation posture guard when a tick outputs `NaN`/`Inf`, and torque-window clamping for scripted strikes when `ActionMap.Window` is enabled.
3. **Multi-Metric Hysteretic Curriculum (`Training/koth/curriculum.py`)**
   - Compound promotion gates (`extra_gates`) checked against `env.reward_log` before stage promotion.
   - Anti-forgetting `anchor_share` parameter in `ladder()` and `domain_rand` stage overrides in `Curriculum.apply()`.

## Regression & Verification Scenarios
- `Training/tests/test_curriculum.py` (pytest + `ruff check` + `ruff format --check`).
- `Assets/_Project/Core/Tests/Editor/TacticalAiTests.cs` (Unity EditMode).
