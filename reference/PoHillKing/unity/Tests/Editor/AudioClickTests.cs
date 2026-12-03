using NUnit.Framework;
using UnityEngine;

namespace PoKingHill.Tests
{
    /// <summary>
    /// The generated sounds never start or stop on a jump: a clip that begins or ends away from zero clicks, and with eight
    /// fighters those clicks added up to a crackle (2026-12-01). Every variant of every SoundPool kind and every voice-matrix
    /// cell of every body.
    /// </summary>
    public class AudioClickTests
    {
        [Test]
        public void EveryHitClipFadesInAndOut()
        {
            foreach (SoundPool.Kind k in System.Enum.GetValues(typeof(SoundPool.Kind)))
                for (int v = 0; v < 3; v++)
                {
                    var x = SoundPool.Samples(k, v);
                    Assert.Less(Mathf.Abs(x[0]), 1e-4f, $"{k} {v} starts at {x[0]}");
                    Assert.Less(Mathf.Abs(x[x.Length - 1]), 0.01f, $"{k} {v} ends at {x[x.Length - 1]}");
                    for (int i = 1; i < SoundPool.FadeIn; i++)
                        Assert.LessOrEqual(Mathf.Abs(x[i]), 0.9f * i / SoundPool.FadeIn + 1e-4f, $"{k} {v} jumps at sample {i}: {x[i]}");
                }
        }

        [Test]
        public void EveryVoiceCellStartsAndEndsQuiet()
        {
            foreach (var body in new[] { 0, 1, 2, 3, 4 })
                foreach (SoundPool.VoiceEmotion e in System.Enum.GetValues(typeof(SoundPool.VoiceEmotion)))
                    for (int level = 1; level <= SoundPool.VoiceLevels; level++)
                    {
                        var x = SoundPool.SynthVoice(body, e, level);
                        Assert.Less(Mathf.Abs(x[0]), 0.02f, $"body {body} {e} {level} starts at {x[0]}");
                        Assert.Less(Mathf.Abs(x[x.Length - 1]), 0.01f, $"body {body} {e} {level} ends at {x[x.Length - 1]}");
                    }
        }
    }
}
