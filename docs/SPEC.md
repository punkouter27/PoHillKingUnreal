# PoHillKingUnreal — Technical Specification

Status: **draft for owner approval** · 2026-12-02 · implements [`PRD.md`](PRD.md) (approved 2026-12-02)

This is the blueprint. No app code, build or training run happens until the owner approves it and
[`../tasks/plan.md`](../tasks/plan.md). When this page and UNITE disagree, UNITE wins
(`../PoPunkouterSoftware/docs/unite/RULES.md`, `training-envelope.json`, the R1 `contract.json`).

---

## 1. Technical assumptions (stated, not asked)

| # | Assumption | Why / evidence |
|---|---|---|
| T1 | **Unreal Engine 5.8**, C++ game module `PoHillKingUnreal` + editor module `PoHillKingUnrealEditor` | UE_5.8 is installed (`C:\Program Files\Epic Games\UE_5.8`); PoBoxUnreal uses the same (`PoBoxUnreal.uproject` `EngineAssociation 5.8`) |
| T2 | **Physics: MuJoCo 4.1.0 through the URLab plugin**, vendored by `Scripts/setup_urlab.ps1` (upstream `efbc5e2` + this repo's own patch). No Chaos on any robot (R33) | R1 `contract.json`: `"mujoco": "4.1.0"`, timestep 0.005, control_dt 0.02. PoBoxUnreal's patch pins URLab to **4.0.0**, so this repo's patch must move the MuJoCo gitlink to **4.1.0**. That is the first risk spike (slice S0) |
| T3 | **Brains run with NNE on the CPU** (ONNX Runtime CPU), with zero per-tick allocations in the obs/policy path (R34) | 8 robots × one 131→28 MLP every 20 ms is well under 1 ms of CPU |
| T4 | **UNITE v3.0** (CONTRACT_MAJOR 3) is pinned in `contracts.lock.json` by `tools/contract.py --pin`. It is a deliberate run, never edited by hand (R26) | Owner Q2, 2026-12-02. The R1 interface hash moved with v3 (`7473551f…`); PoBoxUnreal's lock still has v2's `94377ebae772ff6c` |
| T5 | **Repos share no code** (memory rule). UNITE is *read* at `../PoPunkouterSoftware/docs/unite` and its tools are *shelled out to*. Nothing is imported or copied as a dependency. PoBoxUnreal is a *precedent*. Its patterns are re-implemented here with the `Hill` prefix, not linked | `no-shared-code-between-repos`; PoBoxUnreal AGENTS.md "Repos share no code" |
| T6 | **All training happens in PoPunkouterSoftware** with `docs/unite/tools/unite_train.py`, driven by `scripts/global/unite_pipeline.py`. This repo holds no trainer | memory `training-originates-from-popunkoutersoftware`; the pipeline docstring |
| T7 | **Python helper tools** run through `uv run --no-project --python 3.12 --with mujoco==4.1.0 --with numpy==2.5.5` | same pins as UNITE |
| T8 | **Headless Blender 5.2** builds the arena meshes (`Scripts/blender/*.py`, `blender -b -P`). Unity textures are reused where they are good enough, and FBX/GLB re-exported | Blender 5.2 installed; Unity `reference/PoHillKing/art/mountain/` has `mountain.fbx` + albedo/normal/mask sets |
| T9 | **The robot's look** is the UNITE R1's own `skin.glb` (one bone per body), imported as `SK_unitree_r1_a5_Proxy` and driven by MuJoCo body transforms (R29). Liveries are material instances on it. A Mannequin display retarget is **not** needed for R1-only v1; the IK Retargeter path is set up later for human characters | RULES.md R29 and the `skin.glb` note ("Unreal display meshes may still retarget a Mannequin mesh for looks; `skin.glb` is the model's own skin") |
| T10 | **Audio** is recreated, not ported. The Unity app synthesises its sound (`ImpactSynth.cs`, `SoundPool.cs`, `CrowdRing.cs`) and ships no audio files. v1 uses **MetaSounds** for procedural servo, impact and splash sound, layered with a small set of CC0 one-shot recordings (sources and licences listed in `Content/Audio/LICENSES.md`). Announcer lines are pre-rendered offline with **Windows SAPI** text-to-speech into WAV at build time (`Scripts/build_announcer.ps1`) | no audio files under `PoHillKing/Assets` (checked 2026-12-02) |
| T11 | Saved data (Elo ladder, tournament history, settings) is JSON under `Saved/PoHillKing/`, written atomically (temp file + rename) | PRD rule 14 |
| T12 | The dev machine is an **RTX 2060 6 GB** laptop. A GPU training chunk at 4096 worlds fits (measured 2026-12-02: no nefc overflow at `njmax` 1024) | this session's warp buffer test |

## 2. Architecture

```
PoPunkouterSoftware (UNITE, trains)                 PoHillKingUnreal (this repo, plays)
──────────────────────────────────                  ─────────────────────────────────────────────
unite_pipeline.py run r1_walk                      contracts.lock.json  ◄─ tools/contract.py --pin
  └ unite_train.py --skill walk --backend warp     Source/PoHillKingUnreal/HillContract.gen.h (generated)
       └ eval 10 corners → card → sidecar          world.json  ◄─ check_training.py world
  └ brains.py publish (R44) + run_report (R45)
  └ consumers: PoHillKingUnreal accept_brain.ps1 ──► Scripts/accept_brain.ps1 -Brain <onnx>
               PoBoxUnreal, PoRobotTrain(play.py)         └ game -HillSelfTest -HillBrain=<onnx> → 1 JSON line
```

### 2.1 Runtime modules (C++, `Source/PoHillKingUnreal/`)

| Unit | Responsibility | Pure / engine |
|---|---|---|
| `HillContract.gen.h` | interface numbers and hashes from the lock (131/28, roles, gains, soft limits, default pose). Generated by `tools/contract.py`, never edited | pure |
| `HillConvert.h` | the one MuJoCo↔UE conversion (×100, −y, quat (w,−x,y,−z)) + round-trip test (R32) | pure |
| `HillRoleObs` | builds the 131 floats per robot from MuJoCo state into a preallocated buffer. Must match UNITE `golden_role_obs.npz` to 1e-5 | pure |
| `HillPolicy` | loads an .onnx via NNE CPU; verifies sidecar + lock hashes (R14); OWN vs foreign (`agents/registry.json`) and `portable` (R41); release vs TEST gate (PRD rule 3); one inference for all 8 robots per tick (batch 8) or 8 preallocated calls | engine (NNE) |
| `HillSim` | owns the URLab MuJoCo model of the summit + 8 prefixed R1s; fixed 5 ms physics, 20 ms control; applies `clip(default + a·scale, lo, hi)` as PD targets; writes the R15 scene fingerprint back; parks out robots | engine (URLab) |
| `HillCoach` | per robot, every 1.0 s: chooses (vx, vy, wz) inside the loaded brain's card ranges (walk: vx [−0.4, 0.8], vy ±0.3, wz ±0.5); seek centre → pick target (nearest, or nearest-to-edge) → close in → edge retreat below 0.6 m from the edge line. Reads positions only; never writes physics (PRD rule 9) | pure |
| `HillRules` | the round state machine (PRD §4.2/4.3): edge line, fall rule, 1.5 s confirm, sea timer 20–30 s, nearest-centre tie, knock-out order. Ported from Unity `reference/PoHillKing/training/koth/rules.py` + `reference/PoHillKing/unity/Scripts/Match/MatchDirector.cs` | pure |
| `HillElo` | 1200 / K 32 / K÷(N−1), pairwise from placings, rate-once guard | pure |
| `HillTournament` | single (7) / double (14/15) brackets, seeding 1v8 4v5 2v7 3v6, tie-break chain, history | pure |
| `HillStore` | atomic JSON persistence, ladder reset | pure + file IO |
| `HillGame` (GameMode) | glues rounds, tournaments, demo/attention state machine, speed (0.5/1/2/4× = control ticks per rendered frame, never a different dt) | engine |
| `HillPresentation` | proxy pose update (interpolated, never extrapolated), liveries/number decals, cameras (intro crane, auto-director, hero), sea mesh, VFX, audio events | engine |
| `HillUI` (UMG) | home corners (title UL, gear UR, version `YYMMDD` LR), menu, tournament grid, results, intro cards, Tab `/diag` overlay, TEST banner, volume sliders, colour-safe toggle | engine |
| `HillTests.cpp` | UE automation tests for every pure unit + golden parity + proxy parity | — |

**Pure units** have no `UObject` dependency, so automation tests run them headless and fast.

### 2.2 The world (physics)

The physics is the **flat summit only**. Everything a standing robot can touch while it is "in" stays inside the
envelope (`world.json`, checked by `check_training.py world`):

| Field | Value | Note |
|---|---|---|
| floor_friction | 0.8 | concrete; envelope 0.4–1.2 for app worlds |
| terrain_rough_max_m / slope_max_deg | 0.0 / 0.0 in v1 | flat concrete; up to 3 cm / 8° is allowed later |
| action_latency_ms | 10 | measured DDS + Jetson |
| condim / gravity / control_dt | 3 / [0,0,−9.81] / 0.02 | |
| platform | flat disc **r = 2.80 m**; painted rim at 2.50 m; **edge line r = 2.65 m** (rim + 15 cm, PRD B1) | the flat lip from 2.50 to 2.80 keeps a robot standing at the edge line on flat ground; the 27°+ slope starts at 2.80 |
| slope skirt | a cone mesh from r 2.80 down at 27–40°, collidable | a robot there is already out; it is scenery physics for the tumble |

- A robot that is out over the edge keeps simulating for 2.0 s so it tumbles. It is then parked: removed from
  contact and frozen off-stage, and the visual plays the splash.
- A robot that is out by a fall stays as an obstacle with its policy off. Its joints are PD-held at the default pose
  with the contract gains × 0.3, so it settles limp.
- **The sea is visual only.** It rises from −6 m to the platform height over a per-round duration drawn from
  U(20, 30) s with the round's seed. It never touches physics.

`tools/hill_scene.py` stages the MJCF under `Saved/`. It takes the UNITE `scene.xml` floor contact block, the
platform and skirt, and 8 copies of the R1 `creature.xml` with prefixes `r01_`…`r08_`, set out on a 1.4 m start
ring with yaw facing the centre. `tests/test_world.py` checks that the compiled MJCF and `world.json` agree.

### 2.3 Brain flow and gates

1. **Skill.** The `walk` skill of `unite_eval.SKILL_TASKS` (vx [−0.4, 0.8], vy ±0.3, wz ±0.5). A zero command is
   standing, so one brain covers stand, walk and turn (PRD A1).
2. **Training.**
   - Add the job `r1_walk` to `PoPunkouterSoftware/scripts/global/unite_pipelines.json`:
     - `unite_train.py --creature unitree_r1_a5 --skill walk --backend warp`, in chunks;
     - consumers `PoHillKingUnreal` and `PoBoxUnreal`.
   - The trainer already randomises the full envelope, including the new rocky terrain (`unite_terrain.py`).
   - Optional warm start from the best `r1_stand` chunk.
3. **Export gate.** Run on every `.onnx`:
   `verify_policy.py <onnx> --creature unitree_r1_a5 --check --write --require-card`.
   The sidecar, card, `train_log.csv` (with `r_<term>` for all 10 terms) and run report sit beside it.
4. **Publish.** `brains.py publish` puts it in the shared store (R44). Then `--verify-sidecar --require-portable`
   must pass.
5. **3D viewer.** `/global/unite/live` on the PoPunkouterSoftware site plays the brain.
6. **This game.**
   - `Scripts/fetch_brain.ps1` pulls a brain from the store into `unite/brains/<name>/` (UNITE R52), unchanged, and registers its
     `policy_sha256` in `agents/registry.json`.
   - `HillPolicy::Verify` refuses on any hash mismatch.
   - A non-release card loads only with `-HillTest`, which shows a red **TEST** banner and blocks the Elo write.
7. **PoRobotTrain.** Run its own deploy-path runtime:
   `RobotControl.training.unite.play <onnx> --realistic`, with stand plus pushes. A walk scenario is PoRobotTrain's
   own addition: it is that repo's change and needs the owner's OK.
8. **Robot.** The owner follows `PoRobotTrain/docs/unite_r1_robot_path.md` steps 2–5 (R43). This repo only links to
   it (PRD A5).

### 2.4 Determinism and speed (PRD rule 8)

- **Simulation.** One fixed step (5 ms physics, 20 ms control). The round seed fixes:
  - the sea duration;
  - the start yaws;
  - the coach's random tie-breaks;
  - the reset noise.
- **Spectator speed** only changes how many control ticks run per rendered frame (0.5× = one tick every other
  20 ms of wall time; 4× = 4 ticks). Rendering interpolates between the last two physics states.
- **Proof.** Test `Hill.Determinism` runs a 30 s seeded round at 1× and at 4× headless, and requires identical
  knock-out order and final qpos to the bit.
- **Budget.** At 4×, 8 R1s cost 800 MuJoCo steps per wall second per robot. If the CPU can't hold that, the speed
  menu greys out 4× and says why. Real time must still hold at 1× and 2× (measured in S3).

### 2.5 Observability (`/diag`, Tab or F1)

The overlay shows:
- FPS;
- the policy step mean over the last 50 ticks;
- the brain name, tier and `policy_sha256[:12]`;
- `interface_sha256[:16]` against the lock;
- robots in;
- round time;
- the seed;
- the speed;
- physics steps per second.

The same numbers go to `Saved/Logs/PoHillKingUnreal.log`, one `HILL_DIAG` JSON line every 5 s, for the self-test
and the acceptance script.

## 3. Assets: what moves, what is rebuilt

| From Unity | Decision |
|---|---|
| `reference/PoHillKing/art/mountain/mountain.fbx` + `mountain_*`, `rock_detail_*`, `platform_*`, `boulder_*`, `backdrop_*`, `pole_*`, `banner_*`, `ruin_*` textures | **Bring over the textures** where 2K or better, otherwise upscale or replace with CC0 PBR sets. **Rebuild the meshes** in headless Blender (`Scripts/blender/build_arena.py`): a summit platform with a bevelled rim and painted edge line, a mountain with displacement from `mountain_*` maps, boulders, ruins, banner poles and a backdrop ring. Export as FBX, then import into the UE Python (`Scripts/import_art.py`). |
| `reference/PoHillKing/art/characters/*.glb` (Kim, Trump, Grandpa, Matt, brawler) | **Not used in v1** (R1-only roster). Kept for later UNITE adoption (PRD P2). |
| Unity ML-Agents brains (`RL_Models/`) | **Not used** (PRD out of scope; legacy interface). |
| Procedural audio scripts | **Re-designed** as MetaSounds (T10). |
| Unity UI layout | **Re-designed** in UMG to the fleet home-corner rule. |

**Better than the original** means:
- Lumen GI and reflections;
- a sky atmosphere with volumetric clouds;
- height fog;
- a Water-plugin sea with foam at the shoreline;
- Nanite rock meshes;
- wind on the banners;
- decals for the edge line and numbers.

**Side-by-side screenshots** from the 4 Unity camera angles (`reference/PoHillKing/unity/Scenes/Game.unity`, `unity/Editor/GameScene.cs`; Unity renders in `reference/PoHillKing/screenshots/`) go in `SCREENSHOTS/gfx-<date>/` (engine render, never a
desktop grab).

**Liveries.** 8 colours from a colour-blind-safe palette (Okabe–Ito plus 1 extra), each with large chest and back
numbers. The colour-safe setting adds a pattern per robot (stripes, chevrons, dots…).

## 4. Testing strategy

| Layer | What | Tool |
|---|---|---|
| Contract | lock matches UNITE v3, generated header fresh | `tools/contract.py --check` |
| World | `world.json` inside envelope, MJCF compiles to it | `check_training.py world world.json`, `pytest tests/test_world.py` |
| Obs parity | C++ 131-builder = UNITE golden to 1e-5 (100 states) | `tools/golden_export.py` + `Hill.RoleObs.Golden` |
| Proxy parity | proxy ≤ 1 mm / 0.5° over a 5 s rollout (R34) | `Hill.Proxy.Parity` |
| Conversion | round trip (R32) | `Hill.Convert.RoundTrip` |
| Brain gate | own / foreign-portable / mismatched / non-release refused | `Hill.Policy.Gate` (4 fixture brains) |
| Rules | every round ending, confirm window, draw, sea, tie-breaks | `Hill.Rules.*` (table tests ported from `rules.py`) |
| Elo / brackets | 1v1 = plain Elo, K÷(N−1), rate-once; 7 / 14 / 15 duels; seeding | `Hill.Elo.*`, `Hill.Tournament.*` |
| Determinism | 1× vs 4× bit-identical | `Hill.Determinism` |
| Guard | every .onnx has sidecar, card, log, registry entry | `tools/policy_guard.py` |
| In-game | stand + walk + shove self-test, one JSON verdict | `Scripts/accept_brain.ps1` |
| Visual | screenshots per slice | `Scripts/screenshots.ps1` |

`Scripts/verify_all.ps1` runs all the Python-side checks. With `-Unreal`, it also builds the editor and runs the
automation tests and the self-test.

## 5. Repo layout (target)

```
PoHillKingUnreal/
  PoHillKingUnreal.uproject  AGENTS.md  CLAUDE.md  README.md  .gitignore  .gitattributes
  contracts.lock.json  world.json  pyproject.toml
  Config/  Content/  Plugins/urlab_hill.patch
  Source/PoHillKingUnreal/…  Source/PoHillKingUnrealEditor/…
  Scripts/ setup_urlab.ps1 verify_all.ps1 accept_brain.ps1 fetch_brain.ps1 screenshots.ps1
           build_announcer.ps1 import_art.py build_materials.py  blender/build_arena.py
  tools/   contract.py hill_scene.py golden_export.py policy_guard.py fingerprint.py
  agents/registry.json   unite/brains/   tests/   docs/ PRD.md SPEC.md ROADMAP.md   tasks/ plan.md todo.md
  SCREENSHOTS/
```

## 6. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| **No release-grade R1 walk brain exists yet.** The best R1 stand brain so far falls 12.7×/min at nominal (PoBoxUnreal ROADMAP); the limit is 1. | **High** | The game runs dev brains in TEST mode, so the game slices don't wait on training. Training is its own slice with owner-approved long runs. "Release brain in the game" is the last P0 gate, not the first. |
| URLab does not build against MuJoCo 4.1.0 | Medium | S0 spike, before anything else. If it fails, stop and report. Pinning 4.0.0 would break UNITE v3 parity (R17). |
| 8 R1s at 4× too slow on the laptop CPU | Medium | Measure in S3. Grey out 4× (PRD B3 is P1). |
| A solo-trained brain topples in robot-on-robot contact | Medium | That is the game: a fall is a knock-out. Pushes up to 0.8 m/s are in the envelope. A contact-hardened brain is P2. |
| Coach command changes every 1 s are faster than training (4–10 s resample) | Low–Med | Clamp commands to card ranges. Only change a command when the target changes by > 0.2 m/s or 0.2 rad/s. Measure falls/min with the coach vs a fixed command in S3. |
| UNITE moves again (v3.x) | Medium | The lock pins it. `contract.py --check` fails loudly, and re-pinning is a deliberate step. |
