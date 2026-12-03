# Cleanup, Security, and Optimization Audit Execution (2026-12-01)

## Policy Impact Statement
- **Shipped policies:** None affected. No ONNX weights, observation layouts, or MuJoCo physics parameters were modified.

## Actions Completed
1. **Unreferenced `MjImports` & Orphaned Scene Cleanup:** Removed 18 GUID-verified unreferenced `Assets/Local/MjImports/scene_*` directories (+ `.meta`) and orphaned `Assets/InitTestScene*.unity`.
2. **Training Checkpoint Pruning:** Ran `Training/scripts/prune_runs.py --apply`, deleting 118 intermediate checkpoints & abandoned runs (**587.0 MB** reclaimed).
3. **Root Skeleton & `.gitignore` / `.gitattributes`:** Moved `benchmark.ps1` and `cloud-train.ps1` to `scripts/`, removed `MUJOCO_LOG.TXT` and tracked `perf_unity.json` (added to `.gitignore`), enforced LF on text/code/asset files in `.gitattributes`.
4. **Security & Path-Leak Scrubbing:** Removed all committed `C:\Users\...` paths from `SCREENSHOTS/{grandpa-261020,matt-261201}/make_*.{json,log}` and `ExploreAppProbe.cs`, and replaced local `MatchLog.Folder` display in `HudView.Debug.cs` with `persistentDataPath/matches`.
5. **Deduplication & Zero-Alloc Runtime Optimizations:** Extracted `ObsBuilder.Yaw(double* q)` (eliminating 4 duplicates), switched `SentisPolicyWorker.Evaluate` to zero-alloc `CompleteAllPendingOperations()` + `AsReadOnlySpan()`, and cached `_debugSb` in `HudView.Debug.cs`.
6. **CI/CD & Package Manifest:** Synced `.github/workflows/webgl.yml` to `mujoco==4.1.0` / `mujoco-warp==4.1.0`, enabled `uv` caching, added automated path-leak CI gate, and removed unused `com.unity.modules.timelinefoundation` from `Packages/manifest.json` (`terrain` retained because `org.mujoco` `MjHeightFieldShape` references `UnityEngine.Terrain`).
7. **HUD First-Load Clarity:** Collapsed the 8-slot tournament bracket editor behind an `Edit pairings` toggle in `HudView.Menu.cs`, removed `EMPTY` placeholder cards from the default Agents grid, and removed duplicate player settings (`Win odds`, `Captions`) from `HudView.Debug.cs`.
