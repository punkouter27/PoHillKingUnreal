# reference/PoHillKing — frozen snapshot of the Unity original

Copied on 2026-12-03 from the Unity repo `punkouter27/PoHillKing` at commit `9f5ad657` (master, clean), so that
PoHillKingUnreal no longer needs that repo on disk. **This is reference material, not code of this app.** Nothing here
is built, imported, linked or tested by PoHillKingUnreal. Things are re-implemented in this repo's own style with
the `Hill` prefix, following the no-shared-code rule.

`.meta` files, Unity `Library/`, builds, training runs, mocap and the Unity ML-Agents brains were left out on purpose
(the plan doesn't use them).

| Folder | What | Used by |
|---|---|---|
| `training/koth/rules.py` | Round rules (edge line, 1.5 s confirm, sea, nearest-centre tie, knock-out order) | S2 `HillRules` and its table tests |
| `training/koth/*.py` | The rest of the Unity training package (env, obs, curriculum, build_* MJCF) | background only |
| `unity/Scripts/Match/` | `MatchDirector*.cs`, `Brackets.cs`, `Sea.cs`, `SimSpeed.cs`, `DemoMode.cs`, `IdleClock.cs`, `SocialBooks.cs` (Elo) … | S2 rules, S3 tournaments/Elo, S6 demo/attention |
| `unity/Scripts/Presentation/` | `BroadcastCamera.cs`, `CameraExtras.cs`, `ImpactSynth.cs`, `SoundPool.cs`, `CrowdRing.cs`, `Commentator.cs`, `MatchFx.cs` | S5 sound, S6 camera/director |
| `unity/Scripts/Hud/`, `Settings/`, `Brain/`, `Diagnostics/` | HUD, settings, diag | S6 |
| `unity/Editor/` | `GameScene.cs` (builds the game scene: cameras, summit, props), `ParityBatch.cs` … | S4/S6 layout and camera placement |
| `unity/Tests/` | Editor/PlayMode tests (`BracketTests`, `DemoEloTests`, `TournamentStandardTests` …) | S3 test cases |
| `unity/Scenes/Game.unity` | The main scene (YAML): camera and prop transforms | S4 camera angles, S6 |
| `unity/Data/` | `CameraSettings` and other tuning assets | S6 |
| `scripts/make_mountain_map.py` | The Blender script that made the Unity mountain map | S4 `Scripts/blender/build_arena.py` |
| `scripts/make_*.py` | Character GLB builders (Kim, Trump, Grandpa, Matt, brawler) | later (PRD P2) |
| `art/mountain/` | `mountain.fbx`, the 14 arena textures (albedo/normal/mask) and the Unity `.mat` settings | S4 art |
| `art/export/Mountain.glb` | The exported mountain map | S4 art |
| `art/characters/` | `Kim.glb`, `Trump.glb`, `Grandpa.glb`, `Matt.glb`, `brawler.glb` | later (PRD P2, human characters through UNITE) |
| `screenshots/` | Unity renders: `map-261019` (overview, menu orbit), `gfx-261019`, `review-261201`, `archive/mountain_*`, intro crane, tournament grid | S4/S6 side-by-side "better than Unity" comparison (PRD D1) |
| `docs/`, `ARCHIVE_NOTES.md`, `UNITY-README.md` | The Unity app's own docs, logs and reports | background only |

Binaries (`.glb`, `.fbx`, `.png`) under `reference/` are stored with Git LFS (see `/.gitattributes`).
