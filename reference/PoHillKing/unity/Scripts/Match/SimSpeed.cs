using System.Globalization;
using UnityEngine;

namespace PoKingHill
{
    /// <summary>
    /// Simulation time dilation: how fast the match plays relative to real time. Only Time.timeScale changes; every
    /// physics step is still one 2 ms mj_step with the same inputs, so a match plays out as it would at 1x (the brains
    /// are unaffected), only shown faster or slower.
    ///   spectator  GameSettings.SimSpeed, one of <see cref="Spectator"/> (Settings > Match > Speed)
    ///   headless   -kothSimSpeed N on the command line (0.1..<see cref="MaxHeadless"/>), which overrides the setting;
    ///              above 4x a frame may carry up to 2 s of physics (as the statistics gates, which own timeScale at 50x)
    /// MatchDirector applies <see cref="Base"/> when it starts, on resume and when the setting changes; TimeWarp's slow
    /// motion and hit stop are relative to it and return to it.
    /// </summary>
    public static class SimSpeed
    {
        public static readonly float[] Spectator = { 0.5f, 1f, 2f, 4f };
        public static readonly string[] SpectatorLabels = { "0.5x", "1x", "2x", "4x" };
        public const float MaxHeadless = 100f;

        /// <summary>The -kothSimSpeed value, 0 when absent or not a number.</summary>
        public static float Headless => _cli ??= Parse(Cli.Arg("-kothSimSpeed"));
        static float? _cli;

        /// <summary>A command-line speed: clamped to 0.1..MaxHeadless, 0 = none.</summary>
        public static float Parse(string arg) =>
            float.TryParse(arg, NumberStyles.Float, CultureInfo.InvariantCulture, out float v) && v > 0f ? Mathf.Clamp(v, 0.1f, MaxHeadless) : 0f;

        /// <summary>The nearest spectator speed to <paramref name="v"/> (what the setting stores).</summary>
        public static float Snap(float v)
        {
            float best = 1f, d = float.MaxValue;
            foreach (float s in Spectator) if (Mathf.Abs(s - v) < d) { d = Mathf.Abs(s - v); best = s; }
            return best;
        }

        /// <summary>The time scale a running match uses when nothing slows or pauses it.</summary>
        public static float Base => Headless > 0f ? Headless : GameSettings.SimSpeed;

        /// <summary>The longest frame (s of game time) Unity may simulate at once at this speed: 2 s above 4x so a slow
        /// frame does not throttle a headless run, else Unity's 1/3 s.</summary>
        public static float MaxDeltaFor(float scale) => scale > 4f ? 2f : 1f / 3f;

        public static void Apply()
        {
            Time.timeScale = Base;
            Time.maximumDeltaTime = MaxDeltaFor(Base);
        }
    }
}
