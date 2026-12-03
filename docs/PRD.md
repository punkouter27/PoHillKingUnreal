# PoHillKingUnreal — Product Requirements

Status: **approved by the owner** · 2026-12-02 · supersedes the Unity PoHillKing (kept as a frozen snapshot in `reference/PoHillKing/`)

---

## 1. Executive summary & vision

**PoHillKingUnreal** is king of the hill for real robots. Eight Unitree R1 humanoids start on a flat concrete summit
above a rising sea. Each one walks with the same shared robot brain, and a game-side coach tells it where to go. The
last robot standing on the summit wins. You watch, run tournaments, and follow an Elo ladder.

The game has two jobs, in this order:

1. **Prove the shared brain.** The R1's walking brain is trained once in the UNITE framework (PoPunkouterSoftware),
   on flat ground, slopes and rocky, lumpy terrain. The same brain file is then shown working, unchanged, in four places:
   - the UNITE 3D viewer
   - this game
   - PoRobotTrain's virtual R1
   - the physical R1, at the end and only through PoRobotTrain's safety gate

   PoHillKingUnreal is the first game where that brain has to survive a crowd: bumps, shoves and edges.
2. **Be a better show than the Unity original:**
   - a rebuilt mountain arena with richer terrain, materials, light and weather
   - robots in numbered liveries
   - robot sound design, a crowd and an arena announcer

**Success looks like:**
- A release-grade R1 brain passes all 10 real-Earth test conditions.
- That same brain file loads unchanged in the viewer, in this game and in PoRobotTrain. Every app refuses an
  altered or mismatched brain.
- A full 8-robot free-for-all and a full double-elimination tournament play to the end on your Windows PC, with
  no crashes and with correct results and Elo.
- You prefer the new arena, robots and sound to the Unity version in a side-by-side comparison.

## 2. User personas & target segments

| Persona | Who | Wants |
|---|---|---|
| **The Owner-Spectator** (primary) | You, on your Windows desktop | To watch R1s fight for the hill, run tournaments, see who's on top, and leave it running as a showcase. |
| **The Brain Trainer** | You, in PoPunkouterSoftware | One brain that works everywhere, proven at every stage before it goes near the real robot. |
| **The Robot Operator** | You, with the physical R1 | A clear checklist from "works in the game" to "safe on the robot", with nothing reaching the robot by accident. |

The first version has no public players, no web or mobile version, and no human-controlled fighter: every
robot is driven by its brain and coach.

## 3. Epics & prioritised user stories

Priority: **P0** must ship in v1 · **P1** should ship in v1 · **P2** later.

### Epic A — The shared R1 brain (train once, use everywhere)

**A1 (P0).** As the Brain Trainer, I want to train an R1 brain that can stand, walk forwards, backwards and sideways, and
turn on command, so that every app can steer it.
- It is trained across the real-Earth range: floor grip, weight, motor strength, delay, sensor noise, pushes, slopes
  up to 8°, and the rocky, lumpy terrain up to 3 cm.
- It reaches release grade: at least 10 million training steps, and it passes all 10 test conditions (no more than
  1 fall per minute, speed error ≤ 0.25 m/s, peak motor effort ≤ 90%, zero joint-limit hits).
- It comes with its training card, training log, run report and fingerprint, and it is published to the shared
  brain store.

**A2 (P0).** As the Brain Trainer, I want to watch the new brain in the UNITE 3D viewer, so that I can see it behave
before any app uses it.
- The viewer plays the published brain on the R1 and reproduces the reference motion recorded at training.

**A3 (P0).** As the Owner-Spectator, I want PoHillKingUnreal to load that exact brain file, so that I know the game
uses the real thing.
- The game takes the brain unchanged from the shared store. It checks the fingerprint, and it shows the brain's
  name and grade in the diagnostics overlay.
- A changed, mismatched or non-release brain is refused with a visible "brain incompatible" message. The game
  never adjusts a brain to make it fit.
- While no release brain exists, a development brain may be used only in a clearly labelled **TEST** mode.

**A4 (P0).** As the Robot Operator, I want PoRobotTrain to accept the same brain, so that the virtual R1 runs it
unchanged.
- PoRobotTrain's virtual R1 loads the same file, with the same fingerprint, and stands and walks on command.

**A5 (P1).** As the Robot Operator, I want a written checklist from "accepted by PoRobotTrain" to "on the physical
robot", so that I can finish the robot steps safely myself.
- The checklist covers weighing the robot, calibrating the virtual R1 against it, and comparing real and simulated
  movement (under 5° per joint, at every tick, for at least 10 s).
- It then covers PoRobotTrain's deploy gate and the staged bring-up: gantry, low gain, supported floor, free.
- Each step names who does it and what counts as passing. PoHillKingUnreal never sends anything to the robot.

### Epic B — The hill fight

**B1 (P0).** As the Owner-Spectator, I want a free-for-all of 8 numbered R1s (R1-01 to R1-08) on the summit, so that
the last one standing wins.
- All 8 start on the summit. A robot is **out** when it goes past the edge line, 15 cm beyond the rim of the
  5 m platform, or when it **falls**.
- The round ends in one of three ways:
  - **One robot left:** it wins after a 1.5 s confirmation. If it also leaves during that time, the round is a draw.
  - **None left:** the round is a draw.
  - **The sea reaches the summit** (after 20–30 s): the robot nearest the centre wins.
- A results screen shows places in knock-out order, each robot's Elo and its change, and stays up for 5 s.

**B2 (P0).** As the Owner-Spectator, I want each robot steered by a coach, so that robots seek the hill, pick targets
and push.
- The coach decides only where each robot should walk and turn. The brain does all the balancing and stepping.
- The coach only asks for speeds and turns that the brain was trained for.
- In an observed round, robots move to the centre, choose an opponent (nearest, or the one easiest to push off), close
  in, make contact, and back away from the edge when they are close to it.

**B3 (P1).** As the Owner-Spectator, I want spectator speed control (0.5×, 1×, 2×, 4×), so that I can watch in slow
motion or skip ahead.
- Changing speed changes only how fast time passes on screen. A round plays out exactly the same at every speed.

**B4 (P1).** As the Owner-Spectator, I want a short intro before each round, so that I know who's fighting.
- A crane shot, then a card per robot (number, Elo, wins and losses), all in about 7 s and skippable with any input.

### Epic C — Tournaments & ladder

**C1 (P0).** As the Owner-Spectator, I want 8-seat tournaments of 1v1 duels, so that I can crown a champion.
- **Single elimination:** quarter-finals, semi-finals and final, 7 duels.
- **Double elimination:** a robot is out after its second loss. It is 14 duels, or 15 if the lower-bracket champion
  wins the first grand final.
- The seats can be set by hand, shuffled, or seeded by Elo (1 v 8, 4 v 5, 2 v 7, 3 v 6), so the top two can only
  meet in the final.
- Every duel names a winner, using these tie-breaks in order:
  1. the last one in
  2. the one nearest the centre when time runs out
  3. whoever went over last
  4. the higher Elo
- Each finished tournament is saved to a history (date, format, champion, every duel).

**C2 (P0).** As the Owner-Spectator, I want an Elo ladder across all rounds, so that I can see who is strongest over
time.
- Every robot starts at 1200, with K = 32.
- Every completed round is rated: free-for-all, tournament duels, and demo-mode rounds.
- In a round, every pair of robots counts as one game: finishing ahead is a win, the same place is a draw. K is
  divided by (number of robots − 1), so a 1v1 bout is plain Elo.
- An abandoned round records nothing, and no round counts twice. The ladder survives restarts and can be reset.

### Epic D — Look & sound (better than the original)

**D1 (P0).** As the Owner-Spectator, I want a rebuilt mountain arena, so that the show looks better than the Unity
version.
- A flat concrete summit platform with a clear edge line, and rocky mountain slopes falling to a sea that rises
  during the round.
- Better terrain detail, materials, lighting, sky and weather mood than the Unity version, judged side by side from
  the same camera angles.
- The fighting surface stays inside real-Earth ground limits (see business rules).

**D2 (P0).** As the Owner-Spectator, I want each R1 in a distinct livery with its number, so that I can follow any
robot.
- The 8 colours are clearly different, including for colour-blind viewers (a colour-safe setting), and the numbers
  can be read from the default camera.

**D3 (P0).** As the Owner-Spectator, I want robot sound design, so that a fight sounds physical.
- Sounds for servo whine, footsteps on concrete and on rock, impacts scaled to how hard the hit was, falls,
  going over the edge, and splashing into the sea.

**D4 (P1).** As the Owner-Spectator, I want a crowd and an arena announcer, so that big moments land.
- The crowd reacts more to upsets (knocking off a much better-rated robot) and to the last two left.
- The announcer calls round start, knock-outs, the last two, the winner, and the tournament champion.
- Volume sliders for master, effects, crowd and announcer.

**D5 (P1).** As the Owner-Spectator, I want automatic camera direction, so that I always see the action.
- The camera frames the robots still in and cuts to a robot as it goes over the edge. The winner gets a hero shot.

### Epic E — Showcase & diagnostics

**E1 (P0).** As the Owner-Spectator, I want demo mode, so that the game can run unattended as a showcase.
- After 30 s with no input (keyboard, mouse, gamepad), the menus and HUD hide and free-for-all rounds play back to
  back. Showcase cameras cycle every 6–8 s.
- Any input brings the controls back. The idle time, cameras and dwell time can be adjusted in the editor.

**E2 (P0).** As the Owner-Spectator, I want a diagnostics overlay on Tab, so that I can check health at a glance.
- It shows frame rate, brain step time (rolling average), the brain's name, grade and fingerprint, the number of
  robots still in, and the round time.
- It is readable (strong contrast on a solid panel).

**E3 (P1).** As the Owner-Spectator, I want the window and menus to work at any size, so that the game fits my screen.
- The layout is checked at 1600×900 and in a tall 450×800 window.

### Later (P2) — see §5

Get-up brain · Kim, Trump, Grandpa and Matt as UNITE models · a game-only fighting brain · coach temperaments ·
replays · Heats and daily-seed modes · steeper terrain (needs a UNITE envelope change).

## 4. Core workflows & state machines

### 4.1 Brain journey (one brain file, four stops)

```
Trained (UNITE, PoPunkouterSoftware)
  └─ passes 10 conditions, release grade ──► Published to shared store
       └─ plays correctly ──► Shown in UNITE 3D viewer
            └─ loads unchanged, fingerprint OK ──► Accepted by PoHillKingUnreal
                 └─ loads unchanged ──► Accepted by PoRobotTrain (virtual R1)
                      └─ owner: weigh, calibrate, real-vs-sim < 5°, deploy gate,
                         gantry → low gain → supported floor → free ──► On the physical R1
Any failed check ──► stays at its last passed stop; it is never patched to pass.
```

### 4.2 Round (free-for-all or duel)

```
Menu ─start─► Intro (≈7 s, skippable) ─► Fight ─┬─ one left ─► Confirming (1.5 s) ─┬─ still in ─► Result: winner
                                                │                                   └─ left too ─► Result: draw
                                                ├─ none left ──────────────────────────────────► Result: draw
                                                └─ sea reaches summit ─────────────────────────► Result: nearest centre wins
Result (5 s, Elo shown) ─► next round / next duel / Menu
Any → Menu abandons the round (nothing recorded)
```

### 4.3 Robot within a round

```
Waiting ─► In ─┬─ crosses edge line ─► Out (over the edge) ─► in the sea
               └─ falls ─────────────► Out (fallen): its body stays where it fell as an obstacle
```

### 4.4 Tournament

```
Setup (seats: manual / shuffle / Elo seeding; format: single / double)
  ─► Duel 1 … Duel N (each a 1v1 round, winner by the tie-break order)
  ─► Champion crowned ─► History saved ─► Menu
```

### 4.5 Attention

```
Interactive ─(30 s no input)─► Demo (HUD hidden, cameras cycle, FFA rounds loop) ─(any input)─► Interactive
```

## 5. Scope

| In scope — v1 (MVP) | Out of scope — later |
|---|---|
| One shared R1 brain (stand, walk, turn) at release grade, trained in UNITE including the rocky terrain | Get-up brain (fallen robots get back up) |
| The brain proven in the 3D viewer, this game and PoRobotTrain | Physical-robot deployment itself (owner-run, via PoRobotTrain; v1 delivers the checklist) |
| 8 numbered R1s, free-for-all on the summit, rising sea | Kim, Trump, Grandpa, Matt (Grandpa and Matt need rigged meshes first) |
| Coach-steered fighting | A game-only fighting brain that sees opponents |
| Single and double elimination tournaments, Elo ladder, tournament history | Heats, daily seed and custom modes |
| Rebuilt arena, numbered liveries, robot sound design, crowd, announcer | The Kim/Trump/Grandpa voice matrix (returns with those characters) |
| Spectator speed, intro, auto camera | Replays |
| Demo mode, diagnostics overlay, any window size | Web, mobile, public distribution, the web /diag page, the daily-score service |
| Windows desktop (packaged build plus editor) | Terrain steeper than 8° or rougher than 3 cm (a UNITE change for every app) |
| | Coach temperaments per robot (owner, 2026-12-02: no; variety comes from new brains later) |

The Unity PoHillKing repo and its web build are not changed.

## 6. Business rules & data invariants

**Brain**
1. One brain file, unchanged, everywhere. Its fingerprint must match in the viewer, this game and PoRobotTrain.
2. The game never alters, reorders or rescales a brain to make it load. A mismatch is refused and shown.
3. Normal play uses only release-grade brains. A development brain runs only in a visibly labelled TEST mode, and its
   results never enter the Elo ladder.
4. The brain is trained only in PoPunkouterSoftware's UNITE tools, never inside this game's repo.
5. Nothing in PoHillKingUnreal talks to the physical robot. The robot is reached only through PoRobotTrain's gate,
   after the owner's steps.

**Arena & physics**
6. The fighting surface is real-Earth ground: slopes no steeper than 8°, bumps no higher than 3 cm, normal floor grip,
   Earth gravity. Steeper ground below the edge line is scenery; a robot there is already out.
7. Physics alone decides where robots are. The look of a robot never feeds back into what its brain senses.
8. Spectator speed never changes the result of a round.

**Coach**
9. The coach only chooses where to walk and turn, within the speeds the brain was trained for. It never moves a robot
   directly.

**Rounds & ladder**
10. A robot is out on crossing the edge line or on falling, and an out robot never comes back that round.
11. Every completed round is rated exactly once. An abandoned round is never rated.
12. New robots start at 1200 Elo, K = 32, scaled by 1/(N−1) per round. A robot seated twice counts once, at its best
    place.
13. Every tournament duel produces exactly one winner, by the tie-break order in C1.
14. Saved data (ladder, tournament history, settings) survives restarts. Deleting the ladder resets everyone to 1200.

## 7. Assumptions & open questions

**Confirmed by the owner (2026-12-02):**
- Coach plus portable brain.
- An all-R1 roster of plain numbered robots.
- Free-for-all, tournaments and Elo, sound, demo mode and diagnostics all in v1.
- Windows desktop.
- Brain-first staging (viewer → game → PoRobotTrain → robot).
- A fall eliminates the robot.
- Real-Earth terrain, including the new UNITE rocky terrain.
- The Unity repo is untouched.

**Answered by the owner at approval (2026-12-02):**
- **Q1 — the ladder.** All eight robots stay identical: the same brain and the same coach. Elo is a pure-luck ladder
  for now, and variety comes when new brains are brought in later.
- **Q2 — the UNITE version.** Target the latest UNITE framework, which is v3.0 as of 2026-12-02. The game pins the
  version that is current when it is built, and re-pinning it is a deliberate step.
