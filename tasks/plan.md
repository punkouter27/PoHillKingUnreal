# PoHillKingUnreal — Implementation plan (vertical slices)

Status: **draft for owner approval** · 2026-12-02 · from [`../docs/PRD.md`](../docs/PRD.md) and
[`../docs/SPEC.md`](../docs/SPEC.md)

**How this plan works:**
- Each slice ends in something you can run and see.
- Each slice has acceptance criteria, test assertions, verification steps and a blast radius.
- A slice is done only with evidence: a command and its output, a screenshot, or `file:line`, marked
  PASS / FAIL / NOT VERIFIED.
- Nothing is committed or pushed without your ask.
- No training run longer than 15 minutes without your OK.

**Two tracks run side by side:**
- **Track B (brain):** slices B1 and B2, in PoPunkouterSoftware UNITE.
- **Track G (game):** slices S0–S8, in PoHillKingUnreal.

The game uses a dev brain in TEST mode until B1 delivers a release brain. G8 is where the two tracks meet.

```
S0 skeleton+pins ─► S1 one R1 on the summit ─► S2 eight R1s + coach + rules ─► S3 tournaments+Elo
                                                   │                               │
B1 walk brain (UNITE, dev→release) ─► B2 viewer    ├► S4 arena art ─► S5 sound ─► S6 camera/HUD/demo/diag
                                                   └──────────────────────────────────────────► S7 accept + PoRobotTrain
                                                                                                  └► S8 ROADMAP + release
```

---

## S0 — Skeleton, UNITE v3 pin, URLab on MuJoCo 4.1.0 (risk spike first)

**Build:**
- **URLab spike.** `Scripts/setup_urlab.ps1` vendors URLab `efbc5e2`, then applies `Plugins/urlab_hill.patch`, which
  moves the MuJoCo gitlink to 4.1.0 and adds the UE 5.8 fixes re-derived from PoBox's patch notes. The script
  asserts `mjVERSION_HEADER == 4001000`.
- **Project.** `.uproject` with these plugins: URLab, NNERuntimeORT, NNERuntimeBasicCpu, IKRig, PythonScript,
  EditorScriptingUtilities. Empty `L_Summit` map. Modules `PoHillKingUnreal` and `PoHillKingUnrealEditor`.
- **`tools/contract.py`:**
  - `--pin` writes `contracts.lock.json` from UNITE v3 (R1 interface, morphology and physics hashes, envelope v3);
  - `--check` fails when either is stale;
  - it generates `HillContract.gen.h`.
- **`world.json`** (SPEC §2.2) and **`tools/hill_scene.py`**, which writes `Saved/hill_scene.xml`.
- **Repo files:** `AGENTS.md`, `CLAUDE.md`, `README.md`, `.gitignore` (Binaries, Intermediate, Saved, Plugins/URLab),
  `pyproject.toml`, `tests/`.

**Acceptance:**
- The editor target builds.
- `contract.py --check` exits 0.
- `check_training.py world world.json` prints OK.
- The 8-robot MJCF compiles in Python MuJoCo 4.1.0.

**Test assertions:**
- `test_contract.py`: the lock's `interface_sha256` equals UNITE's v3 R1 value, and `n_obs == 131`, `n_action == 28`.
- `test_world.py`:
  - the compiled floor friction, condim, gravity and timestep equal `world.json`;
  - the platform radius is 2.80 and the edge line is 2.65;
  - there are 8 free joints, with prefixes `r01_`…`r08_`.

**Verify:**
- `Build.bat PoHillKingUnrealEditor Win64 Development` exits 0.
- `uv … tools/contract.py --check`.
- `uv … ../PoPunkouterSoftware/docs/unite/tools/check_training.py world world.json`.
- `pytest tests`.

**Blast radius:** new repo only. If the URLab spike fails, **stop and report**: no fallback to 4.0.0 (it would
break UNITE v3 parity).

## S1 — One R1 stands and walks on the summit (the thinnest playable slice)

**Build:**
- `HillConvert`, `HillRoleObs`, `HillPolicy` (NNE CPU, hash gate, TEST gate), `HillSim` with 1 robot.
- `SK_unitree_r1_a5_Proxy` from UNITE `skin.glb`.
- Grey-box platform.
- `-HillTest` flag with a red TEST banner.
- Pure sim, no human control (owner, 2026-12-02): a fixed, seeded command script drives the one robot in TEST:
  stand 5 s, forward 0.5 m/s, turn left 0.3 rad/s, sideways 0.2 m/s, back 0.2 m/s, stand. Every command is
  clamped to the card ranges.
- Brain: the best current dev brain (an `r1_stand` chunk, or the first `r1_walk` dev chunk once B1 has one), fetched
  unchanged by `Scripts/fetch_brain.ps1` and listed in `agents/registry.json`.

**Acceptance:**
- In `L_Summit -HillTest`, one R1 stands for 20 s, then follows the command script without falling; the measured
  velocity tracks each command within the card's 0.25 m/s error limit.
- `/diag` shows the brain name, tier, `policy_sha256[:12]` and the policy step time.
- A brain with one byte changed is refused, with "brain incompatible" on screen.

**Test assertions:**
- `Hill.RoleObs.Golden`: max abs error ≤ 1e-5 on UNITE's 100 golden states.
- `Hill.Convert.RoundTrip`: error < 1e-9.
- `Hill.Proxy.Parity`: ≤ 1 mm and ≤ 0.5° over a 5 s rollout.
- `Hill.Policy.Gate`:
  - own brain: accepted;
  - foreign non-portable: refused;
  - hash-mismatched: refused;
  - dev brain without `-HillTest`: refused;
  - dev brain with `-HillTest`: accepted with the TEST flag.
- `Hill.Alloc`: zero allocations per tick in the obs and policy path (allocation counter over 500 ticks).

**Verify:**
- `verify_all.ps1 -Unreal`.
- Screenshot `SCREENSHOTS/s1-<date>/standing.png`.
- `policy_guard.py` OK.

**Blast radius:** this repo. It reads UNITE files only.

## S2 — Eight robots, coach and round rules (FFA playable)

**Build:**
- `HillSim` with 8 prefixed R1s.
- `HillCoach`.
- `HillRules`, with the round and robot state machines (PRD §4.2/4.3).
- A seeded round.
- Visual-only rising sea (a grey plane).
- Knock-out handling: over-edge tumble for 2 s then park; fallen robot limp at 0.3× gains.
- Results screen (bare UMG).
- Speed control 0.5/1/2/4×.

**Acceptance:**
- An FFA round plays to an end by all three paths.
- Robots visibly seek the centre, close in, push and retreat from the edge.
- Per-robot falls/min with the coach is reported against a fixed command, for the risk in SPEC §6.

**Test assertions:**
- `Hill.Rules.*`, a table ported from Unity `reference/PoHillKing/training/koth/rules.py`:
  - one left plus 1.5 s confirm → winner;
  - one left who also leaves within 1.5 s → draw;
  - none left → draw;
  - sea → nearest centre wins;
  - knock-out order recorded;
  - an out robot never returns.
- `Hill.Coach`:
  - commands always lie inside the card ranges;
  - a robot within 0.6 m of the edge line gets a command pointing inward;
  - the coach never writes qpos or qvel (pure API).
- `Hill.Determinism`: one seed at 1× and at 4× gives an identical knock-out order and bit-identical final qpos.

**Verify:**
- Headless self-test `-HillSelfTest=ffa`. It prints `HILL_DIAG` lines and a final verdict JSON with the end path.
- Perf log: physics steps/s and FPS at 1×, 2× and 4×. If 4× can't hold real time it is greyed out, and that is
  written down.
- A GIF or screenshots in `SCREENSHOTS/s2-<date>/`.

**Blast radius:** this repo.

## S3 — Tournaments, Elo ladder, persistence

**Build:**
- `HillElo`, `HillTournament`, `HillStore`.
- Tournament setup UI: seats manual, shuffle or Elo; format single or double.
- Bracket grid.
- History list.
- Ladder screen with a reset (confirm dialog).

**Acceptance:**
- A full single (7 duels) and double (14/15) tournament completes, and a champion is saved.
- After a restart, the ladder and history are intact.
- TEST-mode rounds don't touch Elo.

**Test assertions:**
- Elo:
  - a 1v1 equals plain Elo with K 32;
  - in an 8-FFA each pair gets K = 32/7;
  - the same place counts as a draw;
  - the sum of changes is 0 (±1e-9);
  - a round is rated exactly once (a second call is a no-op);
  - an abandoned round is never rated;
  - a robot seated twice is rated once, at its best place.
- Tournament:
  - single elimination is 7 duels;
  - double elimination is 14, or 15 when the lower-bracket champion wins the first grand final;
  - Elo seeding gives 1v8 4v5 2v7 3v6, so seeds 1 and 2 meet only in the final;
  - the tie-break chain applies in order.
- Store:
  - atomic write (a crash during the temp write leaves the old file);
  - reset makes everyone 1200.

**Verify:** automation tests, then a scripted headless tournament `-HillSelfTest=tournament_single` and
`=tournament_double`, then a relaunch to check persistence.

**Blast radius:** this repo, plus `Saved/PoHillKing/*.json` on this machine.

## S4 — Arena art (headless Blender) and liveries

**Build:**
- `Scripts/blender/build_arena.py` (`blender -b -P`): platform with bevelled rim and edge-line UVs, mountain mesh
  using Unity textures (`reference/PoHillKing/art/mountain/`) as displacement and albedo sources, boulders, ruins, banner poles, backdrop.
- `Scripts/import_art.py` imports into UE.
- Nanite rocks, Lumen, sky atmosphere, volumetric clouds, height fog, Water-plugin sea rising on the S2 timer.
- 8 livery material instances (Okabe–Ito palette plus 1) with number decals.
- Colour-safe pattern toggle.

**Acceptance:**
- Side by side with Unity from the 4 matching camera angles, the owner judges it better (PRD D1).
- The numbers can be read from the default camera.
- The collision for the physics platform and edge line is unchanged.

**Test assertions:**
- `fingerprint.py --check`: the scene numbers in the physics are unchanged by the art pass (R15).
- `test_world.py` is still green.
- `Hill.Liveries`: 8 distinct material instances, and every pair's CIEDE2000 ΔE is ≥ 20.

**Verify:** `screenshots.ps1` for the 4 angles, then `SCREENSHOTS/gfx-<date>/unity_vs_unreal_*.png`; FPS at
1600×900 on Epic and High scalability.

**Blast radius:** `Content/`, `Scripts/blender/`, `Art/`. Physics untouched; the fingerprint proves it.

## S5 — Sound: robot SFX, crowd, announcer

**Build:**
- MetaSounds:
  - servo whine driven by joint speed;
  - footsteps on concrete and on rock, from foot-contact events;
  - impacts scaled by contact impulse;
  - fall;
  - over the edge;
  - splash.
- Crowd bed with swells: an upset (Elo gap ≥ 150), the last two left, the winner.
- Announcer lines generated by `Scripts/build_announcer.ps1` (SAPI → WAV): round start, knock-out "R1-0N is out",
  the last two, the winner, the champion.
- Volume sliders for master, SFX, crowd and announcer, saved in settings.
- `Content/Audio/LICENSES.md` for every recorded sample.

**Acceptance:**
- Every event in PRD D3/D4 makes its sound.
- The sliders work and persist.
- No clipping at 8 simultaneous impacts.

**Test assertions:**
- `Hill.AudioEvents`: each rules event (start, KO, last two, win, champion) emits exactly one announcer cue.
- The impact-volume mapping is monotonic in impulse.
- Every file in `Content/Audio` has a row in `LICENSES.md` (checked by a Python test).

**Verify:** a recorded 30 s FFA audio capture (`-HillSelfTest=ffa -AudioCapture`), checking the peak and the event
log.

**Blast radius:** `Content/Audio`, `Scripts/`.

## S6 — Camera, intro, HUD, demo mode, /diag, window sizes

**Build:**
- 7 s intro (crane shot plus 8 robot cards with number, Elo and W/L), skippable.
- Auto-director: frames the robots still in, cuts to an over-the-edge, gives the winner a hero shot.
- Home corners: title UL, gear UR, version `YYMMDD` LR.
- Tab/F1 `/diag` panel (SPEC §2.5).
- Attention state machine: 30 s idle → demo (HUD hidden, FFA loop, cameras cycle every 6–8 s), any input → back.
- Layout at 1600×900 and 450×800.

**Acceptance:**
- PRD B4, D5, E1, E2 and E3 each shown.
- Demo runs for 10 minutes unattended with no errors in the log.

**Test assertions:**
- `Hill.Attention`: idle 30 s → Demo, and keyboard, mouse or gamepad input → Interactive.
- The demo dwell is in [6, 8] s.
- `/diag` fields are present and non-empty.
- Intro is ≤ 7.5 s and skips on input.

**Verify:** screenshots at both window sizes and the diag panel; a 10-minute demo soak log with 0 errors and 0
ensures.

**Blast radius:** `Content/UI`, `Source/…/HillUI*`, `HillGame`.

## B1 — The R1 walk brain (Track B, in PoPunkouterSoftware)

**Build:**
- Add the job `r1_walk` to `scripts/global/unite_pipelines.json`:
  - `unite_train.py --creature unitree_r1_a5 --skill walk --app UNITE --backend warp`;
  - first 1000 iters, then chunks of 500, max 4000, patience 2;
  - consumers PoHillKingUnreal and PoBoxUnreal.
- Optional warm start from the best `r1_stand` chunk (`--resume-from`).
- Uncommitted UNITE changes from today (rocky terrain, NJMAX 1024) are committed first, but only when you ask.

**Steps:**
1. A 10-minute dev chunk, within the standing 15-minute limit. It gives a TEST brain for S1/S2.
2. **With your OK**, the full pipeline run, about 1–3 h per chunk on the RTX 2060.

**Acceptance:**
- A brain with `portable: true` (all 10 corners: ≤ 1 fall/min, vel err ≤ 0.25 m/s, peak torque ≤ 90%, 0 joint-limit
  hits).
- The card is tier `release`.
- Published to the store, with a run report.

**Test assertions:**
- `verify_policy.py <onnx> --creature unitree_r1_a5 --check --write --require-card` → OK.
- `--verify-sidecar --require-portable` → OK.
- `train_log.csv` has the columns `iter, env_steps, wall_s, mean_return, mean_ep_len_s, fall_rate`, plus all 10
  `r_<term>`.
- `eval.json` covers all 10 corners, including `rough` on the rocky terrain.

**Verify:** `unite_pipeline.py status r1_walk`, `eval.json`, the run report page.

**Blast radius:** PoPunkouterSoftware `docs/unite/behaviour_runs/`, `unite_pipelines.json` (one new job), the brain
store (a new blob plus an index row). There are no changes to the trainer or the contract.

**Risk:** this is the long pole (SPEC §6). If two plateaus in a row miss portable, stop and report with the corner
table. Do not tune the envelope down to pass.

## B2 — The brain in the UNITE 3D viewer

**Build:** none expected. The viewer at `/global/unite/live` plays a published brain.

**Acceptance:** the published `r1_walk` brain plays in the viewer and follows commands.

**Verify:** a screenshot from the site (engine/browser render of the page, not a desktop grab).

**Known gap:** the viewer does not draw the new rocky terrain yet. That is a UNITE follow-up, out of this plan.

## S7 — Acceptance: this game, then PoRobotTrain

**Build:**
- `Scripts/accept_brain.ps1 -Brain <onnx>` runs the editor build only if needed, then
  `L_Summit -game -HillSelfTest=accept -HillBrain=<onnx>`:
  - 8 robots stand 5 s, walk 0.5 m/s for 3 s, turn, then take a shove;
  - prints ONE JSON line: `{"app":"PoHillKingUnreal","accepted":…,"refused":…,"robots":[…],"log":…}`.
- Registered as a consumer in the B1 job.

**Acceptance:**
- The release `r1_walk` brain is accepted unchanged: the same `policy_sha256` in this game's registry and in the store.
- PoRobotTrain's `RobotControl.training.unite.play <onnx> --realistic` runs it with ≤ 1 fall/min on stand plus pushes.

**Test assertions:**
- The verdict JSON parses, `accepted:true`, and every robot's `policy_steps > 0`.
- A one-byte-corrupt copy gives `accepted:false` with a refusal reason.

**Verify:**
- `unite_pipeline.py` acceptance output.
- PoRobotTrain's play log.

**Blast radius:**
- This repo.
- PoRobotTrain is **read and run only**. A walk scenario in its `play.py` would be a PoRobotTrain change, so it gets
  asked for first.

## S8 — ROADMAP, robot checklist, v1 release build

**Build:**
- `docs/ROADMAP.md`:
  - status per milestone;
  - get-up brain;
  - human characters (Kim, Trump, Grandpa, Matt through UNITE adoption);
  - fighting brain;
  - rocky arena patches;
  - replays.
- PRD A5 checklist page: links to `PoRobotTrain/docs/unite_r1_robot_path.md`, with who does each step and what
  passes.
- Packaged Windows build (`RunUAT BuildCookRun`), launched and played for one round.

**Acceptance:**
- Every PRD P0 story has a PASS line with evidence in `docs/ROADMAP.md`.
- The packaged build plays a release-brain round.

**Verify:** `verify_all.ps1 -Unreal` all green; the packaged `.exe` run log.

**Blast radius:** docs and build output.

---

## Approval gate

Approving this plan means:
1. S0 starts (code and builds in the new repo).
2. B1 step 1 starts: one 10-minute dev training chunk in PoPunkouterSoftware.

It does **not** approve:
- any commit or push;
- a training run longer than 15 minutes;
- changes in PoRobotTrain or PoBoxUnreal.

Each of those is asked for when it comes up.
