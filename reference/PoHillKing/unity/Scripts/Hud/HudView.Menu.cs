using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace PoKingHill
{
    public partial class HudView
    {
        bool _showBracketEditor;

        // ------------------------------------------------------------------ menu: one scrolling page, Play then Agents then Settings
        // (owner decision 2026-12-01: was three tabs). The page scrolls inside the sheet, which FitSheet keeps between the top
        // bar and the bottom corners; the scroll position survives the rebuild every tap triggers. Tab = 0/1/2 scrolls to
        // that section (the tests and the soak drive it).
        ScrollView _menuScroll; readonly VisualElement[] _menuSections = new VisualElement[TabCount]; float _menuScrollY; bool _scrollToTab;

        void BuildMenu()
        {
            var outer = _sheetBody; _menuCap = -1f;
            _menuScroll = new ScrollView(ScrollViewMode.Vertical) { horizontalScrollerVisibility = ScrollerVisibility.Hidden };
            _menuScroll.AddToClassList("menu-scroll"); _menuScroll.AddToClassList("clip");
            outer.Add(_menuScroll);
            _sheetBody = _menuScroll.contentContainer;
            try
            {
                _menuSections[0] = El("menu-section", _sheetBody);
                BuildPlay(); AppendPlayFeatures();
                _menuSections[1] = El("menu-section", _sheetBody);
                BuildAgents(); AppendAgentsFeatures();
                _menuSections[2] = El("menu-section", _sheetBody);
                BuildSettings(); AppendSettingsFeatures();
            }
            finally { _sheetBody = outer; }
            float y = _menuScrollY; int tab = _tab; bool jump = _scrollToTab; _scrollToTab = false;
            _menuScroll.schedule.Execute(() =>
            {
                if (_menuScroll == null) return;
                _menuScroll.scrollOffset = new Vector2(0, jump ? _menuSections[tab].layout.y : y);
            });
            _menuScroll.verticalScroller.valueChanged += v => _menuScrollY = v;
            FitMenuScroll();
        }

        /// <summary>Caps the menu's scroll view so the sheet ends below the top bar; the rest of the page scrolls.</summary>
        void FitMenuScroll()
        {
            if (_menuScroll == null || _menuScroll.panel == null) return;
            var sheet = _sheet.worldBound; var view = _menuScroll.worldBound;
            if (float.IsNaN(sheet.height) || sheet.height <= 0 || float.IsNaN(_topBar.worldBound.yMax)) return;
            float chrome = sheet.height - view.height;                       // the grab zone and the sheet's padding
            float room = sheet.yMax - (_topBar.worldBound.yMax + 8) - chrome;
            if (room > 0 && Mathf.Abs(_menuCap - room) > 1) { _menuCap = room; _menuScroll.style.maxHeight = room; }
        }
        float _menuCap = -1f;   // the last cap written (a new scroll view starts uncapped: BuildMenu resets it)

        void BuildPlay()
        {
            Text("King of the hill", "h1", _sheetBody);
            Text("Push them off the platform. Two ways to play:", "body", _sheetBody);

            // mode 1: everyone at once
            var ffa = El("mode-card", _sheetBody);
            Text("FREE-FOR-ALL", "mode-tag", ffa);
            Text($"{MatchDirector.FfaPlayers} fighters at once", "mode-title", ffa);
            Text("One round, everyone against everyone. The last fighter left on the platform wins.", "mode-desc", ffa);
            Btn($"Start free-for-all · {MatchDirector.FfaPlayers} fighters", "primary", () => director.QuickMatch(), ffa);

            // mode 2: the knockout, its first-round pairings collapsed by default for first-load clarity
            var cup = El("mode-card", _sheetBody);
            bool dbl = GameSettings.DoubleElimination;
            Text("TOURNAMENT", "mode-tag", cup);
            Text($"{MatchDirector.TournamentPlayers} fighters · 1 v 1 {(dbl ? "double elimination" : "knockout")}", "mode-title", cup);
            Seg(new[] { "Single elimination", "Double elimination" }, dbl ? 1 : 0, i => GameSettings.DoubleElimination = i == 1, cup).AddToClassList("seg-tight");
            Text(dbl ? "14 or 15 duels: out after two losses. Losers drop to the lower bracket; its champion must beat the upper champion twice."
                     : "7 duels: quarter-finals, semi-finals, final. Each duel's winner goes through.", "mode-desc", cup);
            if (_showBracketEditor)
            {
                Text("Quarter-finals · tap a fighter to change it", "hint", cup);
                var pairs = El("bracket-pairs", cup);
                for (int p = 0; p < MatchDirector.TournamentPlayers / 2; p++)
                {
                    var pair = El("bracket-pair", pairs);
                    for (int s = 0; s < 2; s++)
                    {
                        int slot = 2 * p + s;
                        int agent = slot < director.playerSlots.Length ? director.playerSlots[slot] : -1;
                        string badge = agent >= 0 && agent < director.roster.Length ? director.BadgeOf(agent) : "Empty";
                        if (s == 1) Text("v", "bracket-vs", pair);
                        Btn($"{slot + 1:00} {badge}", "player-slot", () => { director.CyclePlayerSlot(slot); RebuildSheet(); }, pair);
                    }
                }
                var seedRow = El("row", cup);
                Btn("Shuffle", "secondary", () => { director.RandomizePlayerSlots(true); RebuildSheet(); }, seedRow);
                Btn("Seed by Elo", "secondary", () => { director.SeedSlotsByElo(); RebuildSheet(); }, seedRow);
            }
            var cupRow = El("row", cup);
            Btn(_showBracketEditor ? "Hide pairings" : "Edit pairings", "secondary", () => { _showBracketEditor = !_showBracketEditor; RebuildSheet(); }, cupRow);
            Btn("Start", "primary next", () => director.StartTournament(GameSettings.DoubleElimination), cupRow);

            Text("More modes", "hint", _sheetBody);
            var more = El("row", _sheetBody); more.name = "more-modes";   // AppendPlayFeatures adds Heats and Daily seed here
            int ticked = director.TickedCount;
            Btn(ticked == 0 ? "Custom (tick in Agents)" : $"Custom · {ticked} agents", "secondary compact", () => director.Launch(), more).SetEnabled(ticked > 0);
            if (director.Status.Length > 0) Text(director.Status, "body", _sheetBody);
        }

        /// <summary>Cells of the Agents grid: 4 x 4 = 16, more rows of four only when the roster outgrows it.</summary>
        public const int GridColumns = 4, GridSlots = 16;
        public static int GridCells(int agents) => Math.Max(GridSlots, (agents + GridColumns - 1) / GridColumns * GridColumns);

        void BuildAgents()
        {
            Text("Agents", "h1", _sheetBody);
            Text(TickHint(), "body", _sheetBody);
            // Render only registered agents (no empty placeholder noise cards on default view)
            var grid = El("grid4 spaced", _sheetBody);
            int n = director.roster.Length;
            for (int i = 0; i < n; i++)
            {
                var f = director.roster[i];
                var card = El("agent", grid); if (f.available && f.inGame) card.AddToClassList("on"); if (!f.available) card.AddToClassList("locked");
                var topRow = El("agent-top", card);
                // the seat palette while it is long enough; with more agents than colours (seven since Trump) evenly spaced hues, so none repeat
                var av = El("avatar", topRow); av.style.backgroundColor = n <= MatchDirector.SeatColors.Length ? MatchDirector.SeatColors[i] : Color.HSVToRGB((float)i / n, 0.62f, 0.95f);
                Text(Initials(f.Badge), "", av);
                Text(f.Badge, "name ellipsis", topRow);
                if (f.available)
                {
                    Text($"Elo {Ladder.Rating(f.name):0}", "meta ellipsis", card);
                    Text($"{Ladder.Wins(f.name)}-{Ladder.Losses(f.name)} · {Ladder.Knockouts(f.name)} KO", "meta ellipsis", card);
                }
                else Text("Locked", "meta", card);
                if (f.available) card.RegisterCallback<ClickEvent>(_ => { f.inGame = !f.inGame; director.RandomizePlayerSlots(); RebuildSheet(); });
                card.tooltip = f.note.Length > 0 ? $"{f.name} · {f.note}" : f.name;
            }
        }

        string TickHint()
        {
            int n = director.TickedCount, bodies = director.bodies.Length;
            return n == 0 ? "Tap agents to tick them for a custom match." : n == 1 ? "One ticked: it fights itself." : n == 2 ? "These two fight." :
                   n <= bodies ? $"All {n} fight at once: the last one on the summit wins." : $"{bodies} of them are drawn for each match.";
        }

        static string Initials(string s) { var parts = s.Split(new[] { ' ', '-' }, StringSplitOptions.RemoveEmptyEntries); return parts.Length == 0 ? "?" : parts.Length == 1 ? parts[0].Substring(0, Math.Min(2, parts[0].Length)).ToUpperInvariant() : (parts[0][0].ToString() + parts[1][0]).ToUpperInvariant(); }

        // ------------------------------------------------------------------ settings: Match | Picture | Sound | Advanced
        // Every optional setting lives on this one page; the defaults (GameSettings) are the plain game.
        void BuildSettings()
        {
            Text("Settings", "h1", _sheetBody);
            Text("Match", "h2", _sheetBody); BuildMatchSettings();
            Text("Picture", "h2", _sheetBody); BuildPictureSettings();
            Text("Sound", "h2", _sheetBody); BuildSoundSettings();
            Text("Advanced", "h2", _sheetBody); BuildAdvancedSettings();
        }

        void BuildMatchSettings()
        {
            int[] roundOpts = { 1, 3, 5, 0 };
            Labeled("Rounds", new[] { "1", "3", "5", "Endless" }, Array.IndexOf(roundOpts, GameSettings.RoundsPerMatch), i => GameSettings.RoundsPerMatch = roundOpts[i]);
            float[] paces = { 1.5f, 1f, 0.7f };
            Labeled("Sea", new[] { "Slow", "Normal", "Fast" }, Nearest(paces, GameSettings.SeaPace), i => GameSettings.SeaPace = paces[i]);
            Labeled("Speed", SimSpeed.SpectatorLabels, Nearest(SimSpeed.Spectator, GameSettings.SimSpeed), i => GameSettings.SimSpeed = SimSpeed.Spectator[i]);
            if (director.maps.Length > 1) { Text("Map", "hint", _sheetBody); Seg(director.maps, director.selectedMap, i => director.selectedMap = i); }
            var grid = El("grid", _sheetBody);
            Chip(grid, "Tale of the tape", GameSettings.Intro, v => GameSettings.Intro = v);
            Chip(grid, "Instant replays", GameSettings.Replays, v => GameSettings.Replays = v);
        }

        void BuildPictureSettings()
        {
            // the tier Auto resolved to is on the telemetry line and in the debug panel (a longer label overflows the segment)
            Labeled("Quality", new[] { "Auto", "Low", "Medium", "High" }, (int)GameSettings.Quality, i => GameSettings.Quality = (Quality)i);
            Text("Cinematic: effects, camera cuts and slow motion at the rim.", "hint", _sheetBody);
            var grid = El("grid", _sheetBody);
            Chip(grid, "Cinematic", GameSettings.Cinematic, v => GameSettings.Cinematic = v);
            Chip(grid, "Colour-safe", GameSettings.ColorSafe, v => { GameSettings.ColorSafe = v; RebuildScoreboard(); });
        }

        void BuildSoundSettings()
        {
            float[] vols = { 0f, 0.3f, 0.6f, 1f }, mix = { 0f, 0.4f, 0.7f, 1f };
            string[] levels = { "Off", "Low", "Mid", "High" };
            Labeled("Master", levels, Nearest(vols, GameSettings.MasterVolume), i => GameSettings.MasterVolume = vols[i]);
            Labeled("Hits", levels, Nearest(mix, GameSettings.SfxVolume), i => GameSettings.SfxVolume = mix[i]);
            Labeled("Ambience", levels, Nearest(mix, GameSettings.AmbienceVolume), i => GameSettings.AmbienceVolume = mix[i]);
            Labeled("Music", levels, Nearest(mix, GameSettings.MusicVolume), i => GameSettings.MusicVolume = mix[i]);
            // the commentator, spoken by the device's own voice where it has one (VoiceCaster.Available)
            var grid = El("grid", _sheetBody);
            Chip(grid, "Commentator voice", GameSettings.Voice, v => GameSettings.Voice = v, VoiceCaster.Available);
        }

        void BuildAdvancedSettings()
        {
            // who free-for-all brains go for (brains were trained 1v1)
            Labeled("3+ fighters", new[] { "Nearest", "Weakest" }, (int)GameSettings.Targeting, i => GameSettings.Targeting = (Targeting)i);
            var grid = El("grid", _sheetBody);
            Chip(grid, "Shoves and jabs", GameSettings.Strikes, v => GameSettings.Strikes = v);
            Chip(grid, "Developer tools", GameSettings.DevTools, v => GameSettings.DevTools = v);
            Btn("Reset all settings", "secondary compact", () => { GameSettings.ResetAll(); RebuildSheet(); }, _sheetBody);
        }

        static int Nearest(float[] opts, float v) { int best = 0; for (int i = 1; i < opts.Length; i++) if (Mathf.Abs(opts[i] - v) < Mathf.Abs(opts[best] - v)) best = i; return best; }

        void Labeled(string label, string[] opts, int selected, Action<int> pick)
        {
            var row = El("row labeled", _sheetBody);
            Text(label, "body", row);
            Seg(opts, selected, pick, row);
        }

        VisualElement Seg(string[] opts, int selected, Action<int> pick, VisualElement parent = null)
        {
            var seg = El("seg", parent ?? _sheetBody);
            for (int i = 0; i < opts.Length; i++) { int k = i; var b = Btn(opts[i], "seg-btn", () => { pick(k); RebuildSheet(); }, seg); if (i == selected) b.AddToClassList("selected"); }
            return seg;
        }

        VisualElement Chip(VisualElement parent, string label, bool on, Action<bool> set, bool enabled = true)
        {
            var chip = El("chip", parent); if (on) chip.AddToClassList("on"); if (!enabled) chip.AddToClassList("locked");
            Text(label, "", chip);
            Text(on ? "ON" : "OFF", "state", chip);
            if (enabled) chip.RegisterCallback<ClickEvent>(_ => { set(!on); if (_sheetKind == SheetKind.Menu) RebuildSheet(); else BuildDebugRows(); });
            return chip;
        }

        // ------------------------------------------------------------------ results
        void BuildResult()
        {
            var r = director.LastResult; if (r.Agents == null) return;
            if (director.TournamentChampion.Length > 0)
                Text("Tournament champion: " + director.TournamentChampion, "h1", _sheetBody);
            Text(r.Winner >= 0 ? "Winner: " + r.WinnerName : "No winner", "h1", _sheetBody);
            var stripe = El("winner-stripe", _sheetBody);
            stripe.style.backgroundColor = r.Winner >= 0 ? MatchDirector.SeatColors[r.Winner % MatchDirector.SeatColors.Length] : new Color(1, 1, 1, 0.2f);
            Text(char.ToUpper(r.How[0]) + r.How.Substring(1), "body", _sheetBody);

            // the knock-out replay, merged into the sheet: tap anywhere on the strip to play from there, drag to scrub
            if (replay != null && replay.Available)
            {
                var strip = El("res-scrub", _sheetBody);
                strip.Add(new Icon(Icon.Kind.Play) { name = "play" }); strip[0].AddToClassList("inline");
                Text("Replay", "", strip);
                Scrub(strip, out _resFill, out _resHead, t => replay.Seek(t), t => { if (!ReplaySystem.Active) { replay.Play(); replay.Seek(t); } });
                strip.RegisterCallback<ClickEvent>(_ => { if (!ReplaySystem.Active) replay.Play(); });
            }

            // units live in the header, so the name column gets the room
            var head = El("res-row res-head", _sheetBody);
            var nameHead = El("res-name grow", head); Text("Fighter", "", nameHead);
            Text("", "res-cell narrow", head);
            Text("Out s", "res-cell", head); Text(ledger != null ? "KO" : "Walk m", "res-cell narrow", head); Text("Top m/s", "res-cell", head);
            var eloHead = El("res-cell elo", head); Text("Elo", "", eloHead);
            for (int i = 0; i < r.Agents.Length; i++)
            {
                var row = El("res-row", _sheetBody);
                var nameBox = El("res-name grow clip", row);
                var dot = El("dot", nameBox); dot.style.backgroundColor = MatchDirector.SeatColors[i % MatchDirector.SeatColors.Length];
                Text(director.BadgeOf(r.Agents[i]), "ellipsis", nameBox);
                string res = r.Winner < 0 ? "T" : r.Winner == i ? "W" : "L";
                Text(res, "res-cell narrow " + (res == "W" ? "win" : res == "L" ? "loss" : ""), row).tooltip = res == "W" ? "win" : res == "L" ? "loss" : "tie";
                float ko = log != null ? log.KnockedOutAt(i) : -1;
                Text(ko >= 0 ? $"{ko:0.0}" : "-", "res-cell", row);
                if (ledger != null)
                {
                    int kos = ledger.Knockouts(director.bodies[i]), ast = ledger.Assists(director.bodies[i]);
                    Text(kos + ast == 0 ? "-" : ast == 0 ? kos.ToString() : $"{kos}+{ast}", "res-cell narrow", row).tooltip = "knock-outs + assists";
                }
                else Text(log != null ? $"{log.PathMetres(i):0.0}" : "", "res-cell narrow", row);
                Text(log != null ? $"{log.TopSpeed(i):0.0}" : "", "res-cell", row);
                float dElo = log != null ? log.RatingDelta(i) : 0;
                float elo = Ladder.Rating(director.NameOf(r.Agents[i], "Robot"));
                var eloBox = El("res-cell elo", row); Text($"{elo:0}", "", eloBox);
                if (Mathf.Abs(dElo) >= 0.5f) Text($"{(dElo >= 0 ? "+" : "")}{dElo:0}", "delta " + (dElo >= 0 ? "up" : "down"), eloBox);
            }
            if (director.InTournament)
            {
                // the round just played (at most 8 lines), then the next match: the whole 15-match tree would not fit
                var b = El("bracket", _sheetBody);
                var bracket = director.Bracket;
                var now = bracket[Mathf.Clamp(director.BracketIndex, 0, bracket.Count - 1)];
                foreach (var m in bracket)
                    if (m.round == now.round)
                        Text($"{m.label}: {director.EntrantName(m.a)} v {director.EntrantName(m.b)}" + (m.winner >= 0 ? $" · {director.EntrantName(m.winner)} wins" : ""), "body", b);
                int nextAt = now.winner >= 0 ? director.BracketIndex + 1 : director.BracketIndex;
                if (director.TournamentChampion.Length == 0 && nextAt < bracket.Count)
                {
                    var n = bracket[nextAt];
                    Text($"Next · {n.label}: {director.EntrantName(n.a)} v {director.EntrantName(n.b)}", "body", b);
                }
            }
            var row2 = El("row spaced", _sheetBody);
            _next = Btn("", "primary next", () => director.Continue(), row2);
            UpdateCountdown();
        }

        void UpdateCountdown()
        {
            bool nextMatch = (director.InTournament && director.TournamentChampion.Length == 0) || (director.InHeatsTournament && director.HeatIndex + 1 < director.HeatsBracket.Count);
            string what = nextMatch ? "Next match" : director.LastRoundOfMatch ? "Main menu" : "Next round";
            int left = Mathf.CeilToInt(director.ResultSecondsLeft);
            if (_next != null) _next.text = $"{what} ({left})";
            string peek = _sheetKind == SheetKind.Result ? $"Results · {left}" : "Menu";
            if (_peek.text != peek) _peek.text = peek;
        }
    }
}
