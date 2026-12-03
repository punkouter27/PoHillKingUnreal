using System;
using UnityEngine;

namespace PoKingHill
{
    /// <summary>
    /// Deterministic, zero-allocation tactical AI subsystem operating within a strict per-frame budget:
    /// - Polar spatial crowd-density &amp; momentum grid (16 sectors x 3 rings)
    /// - Short-horizon 0.4 s kinematic ring-out predictor
    /// - Fixed-capacity per-fighter episodic memory ring buffer
    /// - Multi-factor FFA target utility selector with hysteresis &amp; retaliation
    /// - Tactical goal-mode planner + Capture-Point edge-avoidance command projection
    /// - Deterministic strike kind selector (replaces unseeded Random.value)
    ///
    /// Pure C# math (no MuJoCo pointer dependency) so it is directly unit-testable in EditMode
    /// and bypassed automatically during stats gates (<c>MatchDirector.statsRounds &gt; 0</c>).
    /// </summary>
    public static class TacticalEvaluator
    {
        public enum TacticalMode
        {
            HoldSummit,
            FlankToEdge,
            EdgeFinish,
            RecoverCenter,
            DisengageCrowd
        }

        public struct FighterState
        {
            public int Id;
            public float X, Y, Z;
            public float Vx, Vy;
            public float Yaw;
            public float Up;
            public bool Out;
            public bool Down;
        }

        public struct RolloutPrediction
        {
            public float EndX, EndY;
            public float PeakRadius;
            public float TimeToRingOut; // -1 if stays inside OutRadius
            public bool WillRingOut => TimeToRingOut >= 0f;
        }

        public struct MemoryEvent
        {
            public float Time;
            public int OtherId;
            public byte Kind; // 1 = hit by other, 2 = knocked down, 3 = landed strike
            public float X, Y;
        }

        /// <summary>Fixed-capacity zero-GC ring buffer of recent combat events per fighter.</summary>
        public sealed class FighterMemoryRing
        {
            public const int Capacity = 16;
            readonly MemoryEvent[] _events = new MemoryEvent[Capacity];
            int _head;
            int _count;

            public int Count => _count;
            public float StalemateSeconds;
            public float LastAnchorX, LastAnchorY;
            public bool HasAnchor;

            public void Clear()
            {
                _head = 0;
                _count = 0;
                StalemateSeconds = 0f;
                HasAnchor = false;
            }

            public void Record(float time, int otherId, byte kind, float x, float y)
            {
                _events[_head] = new MemoryEvent { Time = time, OtherId = otherId, Kind = kind, X = x, Y = y };
                _head = (_head + 1) % Capacity;
                if (_count < Capacity) _count++;
            }

            /// <summary>Summed recency-weighted retaliation score for a candidate opponent within <paramref name="horizonSeconds"/>.</summary>
            public float RetaliationWeight(int otherId, float now, float horizonSeconds = 6f)
            {
                float score = 0f;
                for (int i = 0; i < _count; i++)
                {
                    var e = _events[i];
                    if (e.OtherId != otherId || e.Kind != 1) continue;
                    float age = now - e.Time;
                    if (age < 0f || age > horizonSeconds) continue;
                    score += 1f - age / horizonSeconds;
                }
                return Mathf.Clamp01(score);
            }

            /// <summary>Tracks whether the fighter has made net displacement over time to detect deadlocks.</summary>
            public void UpdateStalemate(float x, float y, float dt, float moveThreshold = 0.25f)
            {
                if (!HasAnchor)
                {
                    LastAnchorX = x;
                    LastAnchorY = y;
                    HasAnchor = true;
                    StalemateSeconds = 0f;
                    return;
                }
                float dx = x - LastAnchorX;
                float dy = y - LastAnchorY;
                if (dx * dx + dy * dy >= moveThreshold * moveThreshold)
                {
                    LastAnchorX = x;
                    LastAnchorY = y;
                    StalemateSeconds = 0f;
                }
                else
                {
                    StalemateSeconds += Mathf.Max(0f, dt);
                }
            }
        }

        /// <summary>Preallocated 16-sector x 3-ring polar spatial grid for O(1) crowd-density and momentum queries.</summary>
        public sealed class SpatialRingGrid
        {
            public const int Sectors = 16;
            public const int Rings = 3;
            public const int CellCount = Sectors * Rings;

            readonly float[] _density = new float[CellCount];
            readonly float[] _momX = new float[CellCount];
            readonly float[] _momY = new float[CellCount];

            public void Rebuild(FighterState[] states, int count, float outRadius)
            {
                Array.Clear(_density, 0, CellCount);
                Array.Clear(_momX, 0, CellCount);
                Array.Clear(_momY, 0, CellCount);
                float invR = 1f / Mathf.Max(0.25f, outRadius);

                for (int i = 0; i < count; i++)
                {
                    if (states[i].Out) continue;
                    int cell = CellIndex(states[i].X, states[i].Y, invR);
                    _density[cell] += 1f;
                    _momX[cell] += states[i].Vx;
                    _momY[cell] += states[i].Vy;
                }
            }

            public static int CellIndex(float x, float y, float invOutRadius)
            {
                float r = Mathf.Sqrt(x * x + y * y) * invOutRadius;
                int ring = Mathf.Clamp((int)(r * Rings), 0, Rings - 1);
                float ang = Mathf.Atan2(y, x);
                if (ang < 0f) ang += 2f * Mathf.PI;
                int sector = Mathf.Clamp((int)(ang / (2f * Mathf.PI) * Sectors), 0, Sectors - 1);
                return ring * Sectors + sector;
            }

            /// <summary>Crowd density at (x, y) including immediate neighboring sectors in the same ring.</summary>
            public float LocalDensity(float x, float y, float outRadius)
            {
                float invR = 1f / Mathf.Max(0.25f, outRadius);
                int idx = CellIndex(x, y, invR);
                int ring = idx / Sectors;
                int sec = idx % Sectors;
                int prev = ring * Sectors + (sec + Sectors - 1) % Sectors;
                int next = ring * Sectors + (sec + 1) % Sectors;
                return _density[idx] + 0.5f * (_density[prev] + _density[next]);
            }

            /// <summary>Returns unit vector pointing toward the least crowded sector in the inner safe ring.</summary>
            public Vector2 SafestInnerDirection()
            {
                int bestSec = 0;
                float bestVal = float.MaxValue;
                for (int s = 0; s < Sectors; s++)
                {
                    float d = _density[s] + 0.5f * _density[Sectors + s];
                    if (d < bestVal)
                    {
                        bestVal = d;
                        bestSec = s;
                    }
                }
                float angle = (bestSec + 0.5f) * (2f * Mathf.PI / Sectors);
                return new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
            }
        }

        /// <summary>
        /// Deterministic 4-step analytical kinematic rollout (H = 0.4 s) with dome slope acceleration
        /// to predict whether a fighter is about to cross <paramref name="outRadius"/>.
        /// </summary>
        public static RolloutPrediction PredictRingOut(
            float x, float y, float vx, float vy,
            float outRadius, float plateauRadius = 2.0f, float slopeAccel = 2.4f,
            float horizon = 0.4f, int steps = 4)
        {
            float dt = horizon / Mathf.Max(1, steps);
            float px = x, py = y, pvx = vx, pvy = vy;
            float peakR = Mathf.Sqrt(px * px + py * py);
            float ringOutAt = peakR > outRadius ? 0f : -1f;

            for (int s = 1; s <= steps; s++)
            {
                float r = Mathf.Sqrt(px * px + py * py);
                if (r > plateauRadius && r > 1e-4f)
                {
                    float slopeFactor = Mathf.Clamp01((r - plateauRadius) / Mathf.Max(0.25f, outRadius - plateauRadius));
                    float a = slopeAccel * slopeFactor;
                    pvx += a * (px / r) * dt;
                    pvy += a * (py / r) * dt;
                }
                px += pvx * dt;
                py += pvy * dt;
                float nr = Mathf.Sqrt(px * px + py * py);
                if (nr > peakR) peakR = nr;
                if (ringOutAt < 0f && nr > outRadius) ringOutAt = s * dt;
            }

            return new RolloutPrediction
            {
                EndX = px,
                EndY = py,
                PeakRadius = peakR,
                TimeToRingOut = ringOutAt
            };
        }

        /// <summary>
        /// Multi-factor utility score (higher is better) for selecting target <paramref name="cand"/> from <paramref name="me"/>.
        /// Includes edge vulnerability, proximity, facing alignment, crowding penalty, memory retaliation, and hysteresis.
        /// </summary>
        public static float ScoreTargetUtility(
            in FighterState me,
            in FighterState cand,
            float outRadius,
            bool isCurrentTarget,
            SpatialRingGrid grid = null,
            FighterMemoryRing memory = null,
            float now = 0f)
        {
            float dx = cand.X - me.X;
            float dy = cand.Y - me.Y;
            float dist = Mathf.Sqrt(dx * dx + dy * dy);

            // Proximity [0..1]
            float proximity = 1f / (1f + 0.65f * dist);

            // Edge vulnerability [0..1]: closer to rim + unstable uprightness
            float rCand = Mathf.Sqrt(cand.X * cand.X + cand.Y * cand.Y);
            float rim = Mathf.Clamp01((rCand - 0.8f) / Mathf.Max(0.25f, outRadius - 0.8f));
            float unsteadiness = Mathf.Clamp01(1f - cand.Up);
            float edgeVuln = Mathf.Clamp01(0.65f * rim + 0.35f * unsteadiness);

            // Facing alignment [0..1]
            float alignment = 0.5f;
            if (dist > 1e-3f)
            {
                float dot = (Mathf.Cos(me.Yaw) * dx + Mathf.Sin(me.Yaw) * dy) / dist;
                alignment = 0.5f * (dot + 1f);
            }

            // Do not chase a target already predicted to ring out without intervention
            var pred = PredictRingOut(cand.X, cand.Y, cand.Vx, cand.Vy, outRadius);
            float doomedPenalty = pred.WillRingOut && pred.TimeToRingOut <= 0.25f ? 0.55f : 0f;

            // Crowding penalty from spatial grid
            float crowding = 0f;
            if (grid != null)
            {
                float local = Mathf.Max(0f, grid.LocalDensity(cand.X, cand.Y, outRadius) - 1f);
                crowding = Mathf.Clamp01(local / 4f);
            }

            float retaliation = memory != null ? memory.RetaliationWeight(cand.Id, now) : 0f;
            float hysteresis = isCurrentTarget ? 0.18f : 0f;

            return 0.42f * edgeVuln
                 + 0.38f * proximity
                 + 0.12f * alignment
                 + 0.14f * retaliation
                 - 0.18f * crowding
                 - doomedPenalty
                 + hysteresis;
        }

        /// <summary>Deterministic 5-mode tactical goal planner operating above GoalCommand.</summary>
        public static TacticalMode PlanGoalMode(
            in FighterState me,
            in FighterState target,
            float outRadius,
            SpatialRingGrid grid = null,
            FighterMemoryRing memory = null)
        {
            float myR = Mathf.Sqrt(me.X * me.X + me.Y * me.Y);
            float myMargin = outRadius - myR;
            var myPred = PredictRingOut(me.X, me.Y, me.Vx, me.Vy, outRadius);

            if (myPred.WillRingOut || myMargin < 0.55f)
                return TacticalMode.RecoverCenter;

            if (grid != null && grid.LocalDensity(me.X, me.Y, outRadius) >= 4.5f && myR > 0.6f * outRadius)
                return TacticalMode.DisengageCrowd;

            float targetR = Mathf.Sqrt(target.X * target.X + target.Y * target.Y);
            if (!target.Out && targetR > 0.72f * outRadius)
                return TacticalMode.EdgeFinish;

            if (memory != null && memory.StalemateSeconds >= 4.0f)
                return TacticalMode.FlankToEdge;

            return myR < 0.45f * outRadius ? TacticalMode.HoldSummit : TacticalMode.FlankToEdge;
        }

        /// <summary>
        /// Capture-Point edge-avoidance command projection: when capture point approaches the rim and
        /// the commanded world velocity points outward, projects the command inward along the hill normal.
        /// Operates solely on the policy's trained (vx, vy, wz) command interface.
        /// </summary>
        public static void ApplyEdgeAvoidance(
            float x, float y, float z, float vx, float vy, float yaw,
            float outRadius, float[] cmd, float safeMargin = 0.55f)
        {
            if (cmd == null || cmd.Length < 3) return;
            float cz = Mathf.Max(z, 0.25f);
            float omega0 = Mathf.Sqrt(9.81f / cz);
            float cpX = x + vx / omega0;
            float cpY = y + vy / omega0;
            float cpR = Mathf.Sqrt(cpX * cpX + cpY * cpY);
            float margin = outRadius - cpR;
            if (margin >= safeMargin || cpR < 1e-4f) return;

            float urgency = Mathf.Clamp01((safeMargin - margin) / Mathf.Max(0.1f, safeMargin));
            // Outward unit normal in world frame
            float nx = cpX / cpR, ny = cpY / cpR;
            // Convert body-frame command (cmd[0], cmd[1]) to world frame
            float c = Mathf.Cos(yaw), s = Mathf.Sin(yaw);
            float wx = c * cmd[0] - s * cmd[1];
            float wy = s * cmd[0] + c * cmd[1];

            float outward = wx * nx + wy * ny;
            if (outward > 0f)
            {
                // Remove outward component and bias inward proportional to urgency
                wx -= (outward + 0.5f * urgency) * nx;
                wy -= (outward + 0.5f * urgency) * ny;
                cmd[0] = Mathf.Clamp(c * wx + s * wy, -1f, 1f);
                cmd[1] = Mathf.Clamp(-s * wx + c * wy, -0.5f, 0.5f);
            }
        }

        /// <summary>
        /// Deterministic strike kind arbiter replacing unseeded Random.value in MatchDirector.Shoves.
        /// Selects Shove when target is near the rim or unsteady, otherwise Left/RightJab on target's side.
        /// </summary>
        public static PolicyRunner.StrikeKind ChooseStrikeDeterministic(
            float targetRadius, float outRadius, float targetUp, double side, int fighterIndex, int tickIndex)
        {
            float rim = Mathf.Clamp01((targetRadius - 0.8f) / Mathf.Max(0.25f, outRadius - 0.8f));
            bool preferShove = rim >= 0.45f || targetUp < 0.90f || ((fighterIndex + tickIndex) & 1) == 0;
            if (preferShove) return PolicyRunner.StrikeKind.Shove;
            return side > 0 ? PolicyRunner.StrikeKind.LeftJab : PolicyRunner.StrikeKind.RightJab;
        }
    }
}
