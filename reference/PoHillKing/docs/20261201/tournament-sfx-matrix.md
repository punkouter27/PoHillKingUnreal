# Brackets, Elo 1200, sim speed, 4x4 agent grid, SFX naming (2026-12-01)

Request: an 8-player single/double-elimination bracket and 8-player FFA with automated seeding, configurable
spectator/headless time dilation, persisted stats and Elo (base 1200, K 32), a 4x4 main-menu agent grid with EMPTY
slots, and a 5 emotions x 5 intensities voice matrix with strict `SFX_[AgentID]_[Emotion]_[01-05]` naming that plays
the recording when present and falls back to a procedural voice. The request was written in Unreal terms (UMG,
`USaveGame`, DataTables, MetaSounds); this is a Unity game, so each maps onto what the game already has: UI Toolkit
(`HudView`), JSON in `persistentDataPath` (`ladder.json`, `tournaments/`), `voices.json` + `Resources`, `VoiceSynth`.

Most of it was already in the game (`tournament-standard.md`, 2026-11-22): FFA 8, the 8-player single-elimination
knockout, Elo K 32 with persistence, the 5 x 5 voice matrix with its procedural fallback. What changed:

| Item | Change |
|---|---|
| Double elimination | `Match/Brackets.cs` `BuildDouble`: upper bracket, lower bracket (drops meet survivors in reverse order), grand final, reset final only when the lower champion wins it (14 or 15 duels for 8). `Brackets.Record` moves winners and losers; `MatchDirector.StartTournament(bool)` plays it; the Tournament card has a Single / Double switch (`GameSettings.DoubleElimination`). |
| Seeding | `Brackets.SeedPositions` (1 v 8, 4 v 5, 2 v 7, 3 v 6) and `SeedByRating`; **Seed by Elo** button on the Tournament card (`MatchDirector.SeedSlotsByElo`); headless runs seed automatically. |
| Time dilation | `Match/SimSpeed.cs`: Settings > Match > Speed 0.5x / 1x / 2x / 4x; `-kothSimSpeed N` (0.1-100) overrides it. `TimeWarp` slow motion and hit stop are relative to it. |
| Headless bracket | `-kothTournament single|double [-kothExit]`, editor entry `ParityBatch.RunTournament`. |
| Persistence | Elo and stats in `ladder.json` as before; each finished bracket appended to `persistentDataPath/tournaments/<YYMMDD>.jsonl`. |
| Elo base | **1200** (was 1000), K 32; owner decision in this request. Ratings already saved are not rescaled. |
| 4x4 grid | Agents tab: 16 cells (`HudView.GridCells`), one card per roster agent, the rest `EMPTY` placeholders (`.grid4`, `.agent.empty` in `Hud.uss`). |
| SFX naming | `VoiceManifest.FileOf` = `<id>/SFX_<id>_<Emotion>_<NN>.wav`; `voices.json` regenerated (75 cells, none recorded yet, so nothing moved on disk). `SoundPool.VoiceClip` loads the strict name whenever it exists in `Resources`, even with a stale manifest. Owner decision in this request. |
| Intensity | Knock-out taunt (Insult 2-5) and assist cheer (Happy 1-3) scale with the Elo upset (`SoundPool.UpsetLevel`); equal ratings keep the old 4 and 2. Hits, recovery and wins were already scaled by strength. |

## Policy impact

None retrained, no brain affected:

- Double elimination plays the same 1v1 duels as the single bracket (the brains' training setting) under the same hill
  rule; only the order and number of duels change.
- Time dilation changes `Time.timeScale` only: every physics step is still one 2 ms `mj_step` with the same inputs,
  as `TimeWarp` and the 50x statistics gates already do. The gates still own `timeScale` (`statsRounds > 0` skips it).
- Elo base, seeding, grid, voice names and levels: bookkeeping, presentation and audio.

Regression scenarios: EditMode `BracketTests` (seed placement, Elo seeding, the double bracket's layout, both grand-final
outcomes, 200 random brackets, single elimination through `Record`, sim speed parsing, grid size),
`TournamentStandardTests` (Elo 1200 / K 32, SFX names, upset levels), `VoiceManifestTests` (every cell's strict name),
`DemoEloTests` (now relative to `Ladder.Start`); PlayMode `MatchFlowTests.DoubleEliminationSeedsByEloAndDropsTheLoser`
plus the existing bracket, HUD layout and soak tests.
