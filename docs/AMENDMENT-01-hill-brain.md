# Amendment 01 — one end-to-end hill brain

Status: **DRAFT, awaiting owner approval** · 2026-12-02 · amends [`PRD.md`](PRD.md), [`SPEC.md`](SPEC.md) and
[`../tasks/plan.md`](../tasks/plan.md). Nothing below is built until you approve it. The PRD, SPEC and plan stay as
approved until then.

## 1. The decision being made

You said (2026-12-02): *"the training should teach the agent to balance and move and not fall off the platform, but
also try to push the other humanoids off it"*, and chose **one end-to-end brain** over a coach-plus-walk-brain split.

Today's approved design cannot do that. The R1 brain's UNITE v3 inputs (131 numbers) are the robot's own body only:
joints, tilt, spin, last action and a movement command. It cannot see other robots or the platform edge, so it
cannot learn to push someone off or to keep away from the edge. A hill brain needs a **new UNITE interface** with
those inputs, and that changes several approved rules.

## 2. What changes in the PRD

| PRD today | Amended |
|---|---|
| §1 goal 1, rule 1: one brain file, unchanged, in the viewer, this game, PoRobotTrain and the physical R1 | **Two brains.** The **walk brain** (`r1_walk`, 131 inputs) keeps that whole journey to the physical R1. The **hill brain** (new) is game-only: it never goes to PoRobotTrain or the robot, because it reads perfect simulator positions that the real R1 has no sensors for. |
| B2 / rule 9: a coach steers; the brain only balances and steps | **The hill brain decides everything**: where to go, whom to push, when to back off the edge. The coach is removed from the fight. |
| Out of scope (§6): "a game-only fighting brain that sees opponents" | **In scope** for v1. |
| Q1: all eight robots identical | Unchanged: all eight run the same hill brain. Variety still comes from new brains later. |

Unchanged: the summit, the rules of a round, tournaments and Elo, art, sound, camera, the release-or-TEST gate.

## 3. The hill brain (SPEC additions)

**Inputs (draft, 184 numbers).** The first 131 are exactly the walk interface, so the hill brain can warm-start from
the walk brain instead of learning to stand from zero. The command slot (3) is set to zero. Then 53 hill inputs,
all in the robot's own heading frame:

| Block | Size | What it is |
|---|---|---|
| own position | 2 | where I stand relative to the summit centre (m) |
| edge | 1 | distance to the edge line (m) |
| round | 1 | how far the sea timer has run (0..1) |
| opponents | 7 × 7 = 49 | for each other robot, nearest first: relative position (2), relative velocity (2), relative heading sin/cos (2), still in the round (1) |

**Outputs.** The same 28 joint targets as the walk brain.

**Where it is defined.** UNITE (PoPunkouterSoftware) owns it as a new interface for `unitree_r1_a5` with its own
`interface_sha256`. No repo invents it locally (UNITE R27, R28).

**How it is trained (all in PoPunkouterSoftware, UNITE).**
- Self-play: 8 R1s on the UNITE copy of the summit (`world.json`), all sharing one set of weights.
- To stop the brain only learning to beat itself, opponents are drawn from the current brain and from saved past
  versions.
- Rewards, roughly in order:
  1. a large penalty for leaving the platform or falling;
  2. a reward for each second still in;
  3. a reward for opponents knocked out, credited to the last robot to touch them;
  4. a small pull toward the centre;
  5. the usual torque and joint-limit costs (UNITE R38).
- Curriculum:
  1. alone: hold the centre against random pushes;
  2. against 1 opponent;
  3. against 3;
  4. against 7.

**What "done" means.** It is game-only, so the portability corners stop being the bar.

A **release** hill brain must:
- beat walk-brain-plus-coach robots in at least 70% of 8-robot rounds;
- have 0 self-inflicted falls per minute on flat ground: no falling without contact;
- record no stalled rounds, where nobody moves for 20 s.

## 4. Risks

1. **Compute.** Eight humanoids touching each other cost far more to simulate than one. On the RTX 2060 (6 GB),
   expect hundreds of parallel worlds, not thousands. A first useful hill brain could take **10–30 hours** of
   training, run in chunks with your OK, like `r1_walk`.
2. **Self-play collapse.** Brains that only learn to turtle in the centre. The past-versions pool and the stall rule
   address this. If it still happens, fall back to the plan's coach design for v1.
3. **UNITE work first.** UNITE needs a multi-robot environment and the new interface before any training. Training
   starts only after that.

## 5. Plan changes

| Slice | Change |
|---|---|
| **B1** walk brain | Kept. It is the hill brain's starting point and still goes to PoRobotTrain and the physical R1. The `r1_walk_v2` retrain under interface `baa53c0e` is running. |
| **B3** (new) UNITE hill interface + 8-robot summit env | In PoPunkouterSoftware: the hill interface (its contract and goldens), a multi-agent env, a selftest, and an eval against the walk-plus-coach baseline. |
| **B4** (new) hill self-play training | In PoPunkouterSoftware, in chunks with your OK, until the release bar in §3. |
| **S1** | Unchanged: one R1 on the summit with the walk brain. It proves the physics loop the hill brain will need. |
| **S2** | Eight robots run the hill brain. The hill observation builder replaces `HillCoach`, with a golden test against UNITE. Until B4 delivers, S2 runs walk brain plus a simple coach in TEST mode. |
| **S7** | Split: the walk brain is accepted by PoRobotTrain (as before); the hill brain is accepted by this game only. |

## 6. Your answers needed

1. **Two brains.** The walk brain keeps the physical-robot path, and the hill brain is game-only. Approve?
2. **Perfect positions.** The hill brain reads exact simulator positions of opponents and the edge, with no camera
   or perception. Approve?
3. **Training budget.** Is 10–30 GPU-hours, in chunks you OK, acceptable for B4?
4. **Release bar.** Approve §3: 70% wins against walk plus coach, no self-inflicted falls, no stalls?
