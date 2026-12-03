# Matt, a fifth human body (2026-12-01)

Source: `Assets/Art/Raw/Matt/Matt.glb`, an unrigged AI-generated mesh (a barefoot man in a sweatshirt and shorts,
A-pose, standing on a base plate welded to his soles, a card in his left hand). Owner choices: name Matt, 1.85 m, 100 kg.

## What was done

- **Rig (headless Blender 5.2):** `scripts/make_matt.py` reuses `scripts/make_grandpa.py` through its new
  `configure()` (Grandpa's defaults unchanged) with three replaced steps: the base plate is bisected off just above its
  surface (99th percentile beside the feet, his toes sink into it), the cut soles capped and the plate's rim pieces
  dropped; the hips are centred over the thighs (his belly is far forward); the arms are found outward of the shoulder
  (A-pose hands hang at half height). The mesh comes out closed (0 non-manifold edges), so bone heat skins it directly.
  Walk check: 99.9th-percentile edge stretch x2.2 (worst single edge x8.7, at the groin: his legs slant 12 degrees back
  in the source and are swung upright for the T-pose; Grandpa x1.8 / x4.0). Renders and log: `SCREENSHOTS/matt-261201/`.
- **Physics body:** `Training/koth/build_matt.py`: Trump's strength scaled by gravity torque (100 x 1.85 vs 102 x 1.90,
  x 0.955), Kim's full adult ranges of motion, LOCAL_X trunk capsules. Scenes `Training/assets/matt/`.
  `test_physics_bodies.py` 8/8 for Matt; collision audit: 0 overlaps in zero/rest/T-pose, 2 of 29 joints at swing limits
  (Kim 6, Trump 4, Grandpa 4); passive hold on flat ground upright 2 s, pelvis drift 3.9 mm, symmetric torques.
- **Unity:** testbeds `Testbed_matt_{flat_1p,koth_1p,koth_2p}`; the skin follows his MuJoCo bodies; body-kind tables
  (bio, thud and voice pitch, life-sign softness, voice profile, sound pool), roster entry and get-up brain lookup.
  The roster lists him as unavailable until the game scene has Matt bodies and he has a brain. EditMode 100/100.

## Policy impact

- New policies only: Matt's walker, fighter and get-up brains (character independence: trained from scratch, no other
  body's brain reused). No shipped brain changes.
- `env.HUMANS` gains `matt`; `ROSTER` does not yet, so the other bodies' `_hill` rings are unchanged. When Matt joins
  `ROSTER`, the other bodies' hill rings gain a fourth body (training-only change; their shipped brains, trained 1v1 and
  targeting the nearest opponent, need a re-gate against Matt, not a retrain).
- `GAME_BODIES`: the game is 8 bodies since 2026-12-01 (owner decision; three Kim, three Trump, two Grandpa on one ring
  of eight). When Matt has a fighter it becomes two of each of the four kinds.
- Regression scenarios once trained: Matt's walker trajectory parity, his fighter's duel statistics gate
  (`RunDuelStats("matt", ...)`) and hill-rule mirror duel, the three-way gate with the other humans, and the other
  three bodies' three-way gates re-run with Matt in the field.

## Training results (2026-12-01, MuJoCo 4.1)

| stage | result |
|---|---|
| stand `matt_r0b` (600 it) | pass 3/3: 92 % of pushes survived (2 m/s shoves: 40 %, not a gate) |
| walk `matt_r1b` (1000 it) | pass 3/3: 99 % of pushes survived, speed error 0.12 m/s; r0b and r3 also pass; walker exported |
| push `matt_att1` (r4att, 400 it) | **fail**: decided 10-24 % throughout |
| fighter `matt_fight1` (r4league, 300 it) | **fail**: ejects a standing Matt 1-2 %, goes off himself 29 %, contact 22-28 % (Grandpa on this recipe: 79 %) |
| get-up `matt_getup1` (1600 it) | pass: 99 % up within the 5 s count, median 2.76 s (Kim 1.74 s); exported |

Diagnosis: not MuJoCo 4.1. Grandpa's push stage on 4.1 (`scripts/diag_push_mj41.sh`, 150 of the recipe's 400
iterations) stays in contact 82 % of the time and ejects 25 % with 4 % self-ejections; Matt barely engages and steps off.
A standing 100 kg Matt is hard to topple with the same strength (untrained duels decided 39 % vs Grandpa's 97 %), the
same wall Trump (102 kg) hit before his own rung. Second try: `scripts/matt_bull.sh`, Trump's heavy-body rung
`trump_r4bull` (belly_push 4, arm_contact -1, push_out 1, vmax 0.7) for both stages; exported only at >= 70 %
ejections. If it ships, Matt's roster entry walks at 0.7 like Trump (GameScene.FillRoster) and his duel references use
`--vmax 0.7`.
