"""Tests for the samples that cross the RVC pipeline -> WAV boundary.

The pipeline returns int16; writing it as float clips everything above 1.0 and
the downloaded file sounds distorted while the browser preview sounds fine.
"""
import os
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.audio_utils import to_float32  # noqa: E402

try:
    import numpy as np
except ImportError:  # the cheap CI runner does not install numpy
    np = None

try:
    import soundfile as sf
except ImportError:
    sf = None


@unittest.skipIf(np is None, "numpy is not installed")
class ConversionTests(unittest.TestCase):
    def test_int16_is_scaled_into_unit_range(self):
        data = np.array([-32768, -16384, -1, 0, 1, 16384, 32767], dtype=np.int16)
        out = to_float32(data)
        self.assertEqual(out.dtype, np.float32)
        self.assertAlmostEqual(float(out.min()), -1.0, places=6)
        self.assertAlmostEqual(float(out.max()), 0.99997, places=5)
        self.assertAlmostEqual(float(out[1]), -0.5, places=6)
        self.assertLessEqual(float(np.abs(out).max()), 1.0)

    def test_float_input_is_passed_through(self):
        data = np.array([-0.5, 0.0, 0.25], dtype=np.float32)
        out = to_float32(data)
        np.testing.assert_allclose(out, data)
        self.assertEqual(out.dtype, np.float32)

    def test_int32_is_scaled(self):
        data = np.array([-2147483648, 0, 1073741824], dtype=np.int32)
        out = to_float32(data)
        self.assertAlmostEqual(float(out[0]), -1.0, places=6)
        self.assertAlmostEqual(float(out[2]), 0.5, places=6)

    def test_lists_are_accepted(self):
        out = to_float32([0.0, 0.5, -0.5])
        self.assertEqual(out.dtype, np.float32)
        self.assertAlmostEqual(float(out[1]), 0.5, places=6)


@unittest.skipIf(np is None or sf is None, "numpy and soundfile are required")
class WrittenFileTests(unittest.TestCase):
    def test_int16_pipeline_output_does_not_clip_the_wav(self):
        # Mimic the pipeline: a loud sine peaking at 0.99 of int16 full scale.
        t = np.arange(48000, dtype=np.float64) / 48000.0
        samples = (np.sin(2 * np.pi * 440.0 * t) * 32768 * 0.99).astype(np.int16)
        audio = to_float32(samples)

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.wav")
            sf.write(path, audio, 48000, subtype="PCM_16")
            with wave.open(path) as handle:
                raw = handle.readframes(handle.getnframes())
            written = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0

        peak = float(np.abs(written).max())
        # The regression: a raw int16 array written by soundfile had a crest
        # factor near 1.0 (most samples pinned at full scale).
        self.assertGreater(peak, 0.95)
        self.assertLessEqual(peak, 1.0)
        crest = peak / float(np.sqrt(np.mean(written**2)))
        self.assertGreater(crest, 1.35)


if __name__ == "__main__":
    unittest.main()
