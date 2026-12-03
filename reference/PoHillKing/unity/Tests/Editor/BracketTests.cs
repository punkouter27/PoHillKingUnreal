using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace PoKingHill.Tests
{
    /// <summary>Elo seeding, the double-elimination bracket played front to back, time dilation and the 4 x 4 agent grid.</summary>
    public class BracketTests
    {
        [Test]
        public void SeedPositionsPutTheTopTwoSeedsInOppositeHalves()
        {
            CollectionAssert.AreEqual(new[] { 1, 2 }, Brackets.SeedPositions(2));
            CollectionAssert.AreEqual(new[] { 1, 4, 2, 3 }, Brackets.SeedPositions(4));
            CollectionAssert.AreEqual(new[] { 1, 8, 4, 5, 2, 7, 3, 6 }, Brackets.SeedPositions(8));
            Assert.IsEmpty(Brackets.SeedPositions(6), "only a power-of-two field");
        }

        [Test]
        public void SeedByRatingOrdersAgentsByElo()
        {
            // roster indices 10..17 with ratings 1200 + 10 * index: 17 is seed 1, 10 seed 8
            var agents = Enumerable.Range(10, 8).ToArray();
            var seeded = Brackets.SeedByRating(agents, a => 1200f + 10f * a);
            CollectionAssert.AreEqual(new[] { 17, 10, 14, 13, 16, 11, 15, 12 }, seeded);
            // equal ratings keep the seats' order; a repeated agent takes several seeds
            var ties = Brackets.SeedByRating(new[] { 0, 1, 0, 2 }, a => a == 2 ? 1300f : 1200f);
            CollectionAssert.AreEqual(new[] { 2, 0, 0, 1 }, ties);
        }

        [Test]
        public void DoubleEliminationLayoutForEight()
        {
            var b = Brackets.BuildDouble(8);
            Assert.AreEqual(15, b.Count, "7 upper + 6 lower + grand final + reset");
            Assert.AreEqual(7, b.Count(m => m.side == BracketSide.Upper));
            Assert.AreEqual(6, b.Count(m => m.side == BracketSide.Lower));
            Assert.AreEqual("Upper quarter-final 1", b[0].label);
            Assert.AreEqual("Lower final", b.Last(m => m.side == BracketSide.Lower).label);
            Assert.AreEqual("Grand final", b[13].label); Assert.AreEqual("Grand final reset", b[14].label);
            for (int i = 0; i < 4; i++) { Assert.AreEqual(2 * i, b[i].a); Assert.AreEqual(2 * i + 1, b[i].b); }
            foreach (var m in b)
            {
                if (m.next >= 0) Assert.Greater(m.next, b.IndexOf(m), m.label + ": the winner plays later");
                if (m.loserNext >= 0) Assert.Greater(m.loserNext, b.IndexOf(m), m.label + ": the loser plays later");
                if (m.side == BracketSide.Upper) Assert.GreaterOrEqual(m.loserNext, 0, m.label + ": every upper loser drops to the lower bracket");
                else Assert.AreEqual(-1, m.loserNext, m.label + ": a lower-bracket loss is the second one");
            }
            Assert.IsEmpty(Brackets.BuildDouble(6)); Assert.IsEmpty(Brackets.BuildDouble(2));
            Assert.AreEqual(7, Brackets.BuildDouble(4).Count, "2 upper + 1 upper final + 2 lower + grand final + reset");
            Assert.AreEqual(31, Brackets.BuildDouble(16).Count);
        }

        /// <summary>Plays a bracket front to back with <paramref name="winner"/> choosing each duel's winner; returns the
        /// champion and how many duels were played. Every duel played has both entrants known.</summary>
        static (int champion, int played, Dictionary<int, int> losses) Play(List<MatchDirector.BracketMatch> b, System.Func<MatchDirector.BracketMatch, int> winner)
        {
            var losses = new Dictionary<int, int>();
            for (int i = 0; i < b.Count; i++)
            {
                var m = b[i];
                Assert.GreaterOrEqual(m.a, 0, m.label); Assert.GreaterOrEqual(m.b, 0, m.label); Assert.AreNotEqual(m.a, m.b, m.label);
                int w = winner(m), l = w == m.a ? m.b : m.a;
                losses[l] = losses.TryGetValue(l, out int n) ? n + 1 : 1;
                int champ = Brackets.Record(b, i, w);
                if (champ >= 0) return (champ, i + 1, losses);
            }
            Assert.Fail("no champion");
            return (-1, 0, losses);
        }

        [Test]
        public void UnbeatenUpperChampionEndsItInFourteen()
        {
            var b = Brackets.BuildDouble(8);
            var (champ, played, losses) = Play(b, m => System.Math.Min(m.a, m.b));      // the lower entrant number always wins
            Assert.AreEqual(0, champ);
            Assert.AreEqual(14, played, "no reset: the upper champion was unbeaten");
            Assert.IsFalse(losses.ContainsKey(0));
            for (int e = 1; e < 8; e++) Assert.AreEqual(2, losses[e], $"entrant {e}: out after two losses (the runner-up's second is the grand final)");
        }

        [Test]
        public void LowerChampionWinningTheGrandFinalForcesAReset()
        {
            var b = Brackets.BuildDouble(8);
            // entrant 0 wins everything but loses its grand final; then wins the reset
            int grand = b.FindIndex(m => m.side == BracketSide.GrandFinal);
            var (champ, played, losses) = Play(b, m =>
                m.side == BracketSide.GrandFinal ? System.Math.Max(m.a, m.b) : System.Math.Min(m.a, m.b));
            Assert.AreEqual(15, played, "the reset was played");
            Assert.AreEqual(b[grand].a, champ, "the upper champion wins the reset");
            Assert.AreEqual(1, losses[champ]);
            Assert.AreEqual(2, losses[b[grand].b], "the lower champion is out after its second loss");
        }

        [Test]
        public void EverySeedingOutcomePlaysToAChampion()
        {
            // random winners: the bracket never asks for an unknown entrant and never eliminates anyone with one loss
            var rng = new System.Random(7);
            for (int run = 0; run < 200; run++)
            {
                var b = Brackets.BuildDouble(8);
                var (champ, played, losses) = Play(b, m => rng.Next(2) == 0 ? m.a : m.b);
                Assert.That(played == 14 || played == 15);
                Assert.That(!losses.ContainsKey(champ) || losses[champ] <= 1);
                Assert.AreEqual(7, losses.Count(kv => kv.Key != champ && kv.Value == 2), "everyone else is out after exactly two losses");
            }
        }

        [Test]
        public void SingleEliminationStillPlaysThroughRecord()
        {
            var b = MatchDirector.BuildBracket(8);
            var (champ, played, _) = Play(b, m => System.Math.Max(m.a, m.b));
            Assert.AreEqual(7, champ); Assert.AreEqual(7, played);
        }

        [Test]
        public void SimSpeedSettingsAndHeadlessOverride()
        {
            Assert.AreEqual(2f, SimSpeed.Snap(2.2f)); Assert.AreEqual(0.5f, SimSpeed.Snap(0.1f)); Assert.AreEqual(4f, SimSpeed.Snap(50f));
            Assert.AreEqual(SimSpeed.Spectator.Length, SimSpeed.SpectatorLabels.Length);
            Assert.AreEqual(8f, SimSpeed.Parse("8")); Assert.AreEqual(SimSpeed.MaxHeadless, SimSpeed.Parse("1000")); Assert.AreEqual(0.1f, SimSpeed.Parse("0.01"));
            Assert.AreEqual(0f, SimSpeed.Parse(null)); Assert.AreEqual(0f, SimSpeed.Parse("fast")); Assert.AreEqual(0f, SimSpeed.Parse("-2"));
            Assert.AreEqual(2f, SimSpeed.MaxDeltaFor(50f)); Assert.AreEqual(1f / 3f, SimSpeed.MaxDeltaFor(4f), 1e-6);
        }

        [Test]
        public void AgentGridIsFourByFour()
        {
            Assert.AreEqual(16, HudView.GridCells(0));
            Assert.AreEqual(16, HudView.GridCells(3), "three agents, thirteen EMPTY slots");
            Assert.AreEqual(16, HudView.GridCells(16));
            Assert.AreEqual(20, HudView.GridCells(17), "a fifth row only when the roster outgrows it");
        }
    }
}
