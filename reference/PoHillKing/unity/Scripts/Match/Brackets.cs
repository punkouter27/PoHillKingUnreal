using System;
using System.Collections.Generic;

namespace PoKingHill
{
    /// <summary>Which part of an elimination bracket a duel belongs to.</summary>
    public enum BracketSide { Upper, Lower, GrandFinal, Reset }

    /// <summary>One finished tournament, a line of persistentDataPath/tournaments/&lt;YYMMDD&gt;.jsonl (MatchDirector).</summary>
    [Serializable]
    public class TournamentRecord
    {
        [Serializable] public class Duel { public string label, a, b, winner; }
        public string utc, format, champion;
        public float simSpeed = 1f;
        public List<Duel> duels = new();
        public static string Folder => System.IO.Path.Combine(UnityEngine.Application.persistentDataPath, "tournaments");
    }

    /// <summary>
    /// The knockout brackets as pure data (EditMode-tested; MatchDirector plays them): seed order by Elo, the
    /// double-elimination layout and how a decided duel moves its winner and loser on. Entrant numbers are the menu's
    /// tournament seats (0-7 = 01-08). Matches are listed in an order that can be played front to back: every duel's
    /// two entrants are known once the duels before it are decided.
    /// </summary>
    public static class Brackets
    {
        /// <summary>Standard seed placement for a power-of-two field: position p holds seed SeedPositions(n)[p]
        /// (1-based). 8 entrants: 1 v 8, 4 v 5, 2 v 7, 3 v 6, so seeds 1 and 2 can only meet in the final.</summary>
        public static int[] SeedPositions(int n)
        {
            if (n < 2 || (n & (n - 1)) != 0) return Array.Empty<int>();
            var seeds = new List<int> { 1 };
            while (seeds.Count < n)
            {
                int size = 2 * seeds.Count; var next = new List<int>(size);
                foreach (int s in seeds) { next.Add(s); next.Add(size + 1 - s); }
                seeds = next;
            }
            return seeds.ToArray();
        }

        /// <summary>The same agents (roster indices) re-ordered into bracket positions by rating: highest rating = seed 1,
        /// equal ratings keep their current order. An agent seated more than once takes several seeds.</summary>
        public static int[] SeedByRating(IReadOnlyList<int> agents, Func<int, float> rating)
        {
            int n = agents.Count;
            var pos = SeedPositions(n);
            if (pos.Length == 0) return new List<int>(agents).ToArray();
            var order = new List<int>(n); for (int i = 0; i < n; i++) order.Add(i);
            var r = new float[n]; for (int i = 0; i < n; i++) r[i] = rating(agents[i]);
            order.Sort((x, y) => r[x] != r[y] ? r[y].CompareTo(r[x]) : x.CompareTo(y));
            var result = new int[n];
            for (int p = 0; p < n; p++) result[p] = agents[order[pos[p] - 1]];
            return result;
        }

        /// <summary>A double-elimination bracket for a power-of-two field of at least 4: a fighter is out after its second
        /// loss. Upper bracket as single elimination; its losers drop into the lower bracket (each later drop meets the
        /// lower-bracket survivors in reverse order, so early rematches are rare); the upper champion meets the lower
        /// champion in the grand final, and a reset final is played only when the lower champion wins it (both then have
        /// one loss). 8 entrants: 7 upper + 6 lower + grand final (+ reset) = 14 or 15 duels.</summary>
        public static List<MatchDirector.BracketMatch> BuildDouble(int entrants)
        {
            var list = new List<MatchDirector.BracketMatch>();
            if (entrants < 4 || (entrants & (entrants - 1)) != 0) return list;
            int k = 0; while ((1 << k) < entrants) k++;

            var win = new Dictionary<MatchDirector.BracketMatch, (MatchDirector.BracketMatch to, int slot)>();
            var lose = new Dictionary<MatchDirector.BracketMatch, (MatchDirector.BracketMatch to, int slot)>();
            var stages = new List<List<MatchDirector.BracketMatch>>();
            List<MatchDirector.BracketMatch> Stage(int count, BracketSide side, Func<int, string> label)
            {
                var s = new List<MatchDirector.BracketMatch>(count);
                for (int i = 0; i < count; i++) s.Add(new MatchDirector.BracketMatch { side = side, label = label(i) });
                stages.Add(s); return s;
            }

            // upper bracket rounds, each built when its stage comes up (stages are listed in play order)
            var upper = new List<MatchDirector.BracketMatch>[k];
            int lowerRound = 0;
            string UpperName(int matches, int i) => matches switch
            {
                1 => "Upper final", 2 => $"Upper semi-final {i + 1}", 4 => $"Upper quarter-final {i + 1}", _ => $"Upper round of {2 * matches} · {i + 1}",
            };

            upper[0] = Stage(entrants / 2, BracketSide.Upper, i => UpperName(entrants / 2, i));
            for (int i = 0; i < upper[0].Count; i++) { upper[0][i].a = 2 * i; upper[0][i].b = 2 * i + 1; }

            // lower round 1: the first upper round's losers, paired as they lost
            lowerRound++;
            int lr1 = lowerRound;
            var survivors = Stage(entrants / 4, BracketSide.Lower, i => $"Lower round {lr1} · {i + 1}");
            for (int i = 0; i < upper[0].Count; i++) lose[upper[0][i]] = (survivors[i / 2], i % 2);

            for (int r = 1; r < k; r++)
            {
                int m = entrants >> (r + 1);
                upper[r] = Stage(m, BracketSide.Upper, i => UpperName(m, i));
                for (int i = 0; i < upper[r - 1].Count; i++) win[upper[r - 1][i]] = (upper[r][i / 2], i % 2);

                // drop round: lower survivors (slot a) against this upper round's losers in reverse order (slot b)
                lowerRound++;
                int lrd = lowerRound; bool lowerFinal = r == k - 1;
                var drop = Stage(m, BracketSide.Lower, i => lowerFinal ? "Lower final" : $"Lower round {lrd} · {i + 1}");
                for (int i = 0; i < m; i++) { win[survivors[i]] = (drop[i], 0); lose[upper[r][m - 1 - i]] = (drop[i], 1); }
                survivors = drop;
                if (m > 1)
                {
                    lowerRound++;
                    int lrc = lowerRound;
                    var cons = Stage(m / 2, BracketSide.Lower, i => $"Lower round {lrc} · {i + 1}");
                    for (int i = 0; i < m; i++) win[drop[i]] = (cons[i / 2], i % 2);
                    survivors = cons;
                }
            }

            var grand = Stage(1, BracketSide.GrandFinal, _ => "Grand final")[0];
            var reset = Stage(1, BracketSide.Reset, _ => "Grand final reset")[0];
            win[upper[k - 1][0]] = (grand, 0);
            win[survivors[0]] = (grand, 1);

            for (int s = 0; s < stages.Count; s++) foreach (var match in stages[s]) { match.round = s; list.Add(match); }
            foreach (var match in list)
            {
                if (win.TryGetValue(match, out var w)) { match.next = list.IndexOf(w.to); match.nextSlot = w.slot; }
                if (lose.TryGetValue(match, out var l)) { match.loserNext = list.IndexOf(l.to); match.loserSlot = l.slot; }
            }
            grand.next = list.IndexOf(reset);          // used only when the lower champion wins (Record)
            return list;
        }

        /// <summary>Records that entrant <paramref name="winner"/> won duel <paramref name="at"/> and moves both fighters
        /// on. Returns the champion's entrant number once the bracket is decided, else -1. A grand final won by the upper
        /// champion (slot a, still unbeaten) ends the bracket; won by the lower champion it fills the reset final.</summary>
        public static int Record(IList<MatchDirector.BracketMatch> bracket, int at, int winner)
        {
            var m = bracket[at];
            if (winner != m.a && winner != m.b) return -1;
            m.winner = winner;
            int loser = winner == m.a ? m.b : m.a;
            if (m.side == BracketSide.GrandFinal)
            {
                if (winner == m.a || m.next < 0) return winner;
                var reset = bracket[m.next]; reset.a = m.a; reset.b = m.b;
                return -1;
            }
            if (m.next < 0) return winner;
            Place(bracket[m.next], m.nextSlot, winner);
            if (m.loserNext >= 0) Place(bracket[m.loserNext], m.loserSlot, loser);
            return -1;
        }

        /// <summary>Slot 0 = a, 1 = b, -1 = the first free one (the single-elimination bracket's order).</summary>
        static void Place(MatchDirector.BracketMatch to, int slot, int entrant)
        {
            if (slot == 0 || (slot < 0 && to.a < 0)) to.a = entrant; else to.b = entrant;
        }
    }
}
