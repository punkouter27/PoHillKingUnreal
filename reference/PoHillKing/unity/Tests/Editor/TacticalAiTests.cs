using NUnit.Framework;
using UnityEngine;

namespace PoKingHill.Tests
{
    public class TacticalAiTests
    {
        [Test]
        public void SpatialRingGrid_TracksDensityAndSafestInnerSector()
        {
            var grid = new TacticalEvaluator.SpatialRingGrid();
            var states = new[]
            {
                new TacticalEvaluator.FighterState { Id = 0, X = 0.5f, Y = 0.0f, Up = 1f },
                new TacticalEvaluator.FighterState { Id = 1, X = 0.6f, Y = 0.1f, Up = 1f },
                new TacticalEvaluator.FighterState { Id = 2, X = 0.55f, Y = -0.05f, Up = 1f },
                new TacticalEvaluator.FighterState { Id = 3, X = -2.0f, Y = 0.0f, Up = 1f, Out = true },
            };

            grid.Rebuild(states, states.Length, 2.8f);
            Assert.GreaterOrEqual(grid.LocalDensity(0.55f, 0.0f, 2.8f), 2.5f);
            Assert.AreEqual(0f, grid.LocalDensity(-2.0f, 0.0f, 2.8f), 1e-4f);

            Vector2 safe = grid.SafestInnerDirection();
            Assert.AreEqual(1f, safe.magnitude, 1e-3f);
            // Safest direction must not point into the crowded +X sector
            Assert.Less(safe.x, 0.85f);
        }

        [Test]
        public void PredictRingOut_DetectsOutwardMomentumCrossingRim()
        {
            var falling = TacticalEvaluator.PredictRingOut(2.4f, 0f, 1.5f, 0f, outRadius: 2.8f);
            Assert.IsTrue(falling.WillRingOut);
            Assert.Greater(falling.TimeToRingOut, 0f);
            Assert.LessOrEqual(falling.TimeToRingOut, 0.4f);

            var safe = TacticalEvaluator.PredictRingOut(0.3f, 0.2f, 0.1f, -0.1f, outRadius: 2.8f);
            Assert.IsFalse(safe.WillRingOut);
            Assert.Less(safe.PeakRadius, 2.8f);
        }

        [Test]
        public void FighterMemoryRing_RetaliationDecaysAndTracksStalemate()
        {
            var mem = new TacticalEvaluator.FighterMemoryRing();
            mem.Record(time: 10f, otherId: 2, kind: 1, x: 0f, y: 0f);
            Assert.AreEqual(1, mem.Count);
            Assert.Greater(mem.RetaliationWeight(2, now: 11f), 0.5f);
            Assert.AreEqual(0f, mem.RetaliationWeight(2, now: 20f), 1e-4f);
            Assert.AreEqual(0f, mem.RetaliationWeight(3, now: 11f), 1e-4f);

            mem.UpdateStalemate(0f, 0f, 0.1f);
            mem.UpdateStalemate(0.05f, 0.05f, 2.0f);
            Assert.AreEqual(2.0f, mem.StalemateSeconds, 1e-4f);
            mem.UpdateStalemate(0.5f, 0f, 0.1f);
            Assert.AreEqual(0f, mem.StalemateSeconds, 1e-4f);
        }

        [Test]
        public void ScoreTargetUtility_PrefersRimVulnerableAndAppliesHysteresis()
        {
            var me = new TacticalEvaluator.FighterState { Id = 0, X = 0f, Y = 0f, Yaw = 0f, Up = 1f };
            var centerSafe = new TacticalEvaluator.FighterState { Id = 1, X = 1.2f, Y = 0f, Up = 1f };
            var rimUnsteady = new TacticalEvaluator.FighterState { Id = 2, X = 2.3f, Y = 0f, Up = 0.65f };

            float uSafe = TacticalEvaluator.ScoreTargetUtility(me, centerSafe, 2.8f, false);
            float uRim = TacticalEvaluator.ScoreTargetUtility(me, rimUnsteady, 2.8f, false);
            Assert.Greater(uRim, uSafe);

            float uWithHyst = TacticalEvaluator.ScoreTargetUtility(me, centerSafe, 2.8f, true);
            Assert.Greater(uWithHyst, uSafe + 0.15f);
        }

        [Test]
        public void ApplyEdgeAvoidance_ProjectsOutwardCommandInwardNearRim()
        {
            float[] cmd = { 0.9f, 0f, 0f }; // forward along +X
            TacticalEvaluator.ApplyEdgeAvoidance(
                x: 2.45f, y: 0f, z: 0.75f, vx: 0.6f, vy: 0f, yaw: 0f,
                outRadius: 2.8f, cmd: cmd);
            Assert.Less(cmd[0], 0f, "Outward command near rim should be projected inward");
        }

        [Test]
        public void ChooseStrikeDeterministic_IsSeedFreeAndFavorsShoveNearRim()
        {
            var nearRim = TacticalEvaluator.ChooseStrikeDeterministic(2.4f, 2.8f, 0.95f, side: 0.2, fighterIndex: 1, tickIndex: 2);
            Assert.AreEqual(PolicyRunner.StrikeKind.Shove, nearRim);

            var a = TacticalEvaluator.ChooseStrikeDeterministic(0.5f, 2.8f, 0.99f, side: 0.3, fighterIndex: 0, tickIndex: 1);
            var b = TacticalEvaluator.ChooseStrikeDeterministic(0.5f, 2.8f, 0.99f, side: 0.3, fighterIndex: 0, tickIndex: 1);
            Assert.AreEqual(a, b);
            Assert.AreEqual(PolicyRunner.StrikeKind.LeftJab, a);
        }

        [Test]
        public void ValidatePolicyContract_AcceptsValidDimsAndRejectsMismatches()
        {
            var spec = new JointMapSpec { joints = new string[29], sim_dt = 0.005f, decimation = 4 };
            Assert.IsTrue(PolicyRunner.ValidatePolicyContract(103, spec, null, out _));
            Assert.IsTrue(PolicyRunner.ValidatePolicyContract(112, spec, null, out _));
            Assert.IsTrue(PolicyRunner.ValidatePolicyContract(121, spec, null, out _));

            Assert.IsFalse(PolicyRunner.ValidatePolicyContract(99, spec, null, out string reason));
            Assert.IsNotEmpty(reason);
        }
    }
}
