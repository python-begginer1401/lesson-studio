import io
from pathlib import Path
import tempfile
import unittest
import wave

from install_models import store
from render import provider, read_audio, schedule, verified, eye_patches


class UnitTests(unittest.TestCase):
    def test_absolute_motion_timeline(self):
        all_frames = schedule(0, 90000, "lesson-A")
        self.assertNotEqual(all_frames, schedule(0, 90000, "lesson-B"))
        for at in [0, 52, 7500, 22500, 45000, 89958]:
            self.assertEqual(all_frames[at:at + 42], schedule(at, 42, "lesson-A"))
        self.assertTrue(any(all_frames))
        self.assertLessEqual(max(all_frames), 12)

    def test_explicit_provider(self):
        self.assertEqual(provider("cpu", ["CPUExecutionProvider"]), "CPUExecutionProvider")
        self.assertEqual(provider("cuda", ["CUDAExecutionProvider"]), "CUDAExecutionProvider")
        with self.assertRaises(RuntimeError):
            provider("cuda", ["CPUExecutionProvider"])

    def test_reject_wrong_presenter(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            np.savez(Path(tmp) / "zainab.npz", avatar="wrong-portrait")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                eye_patches("zainab", None, None, None, tmp)

    def test_bad_times(self):
        for pos, count, seed in [(-1, 0, "test"), (0, -1, "test"), (0, 1, "")]:
            with self.assertRaises(ValueError):
                schedule(pos, count, seed)

    def test_digest_and_cap(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "weights"
            for limit in (0, 100):
                with self.assertRaises(ValueError):
                    store(io.BytesIO(b"bad"), p, "0" * 64, limit)
                self.assertFalse(any(Path(d).iterdir()))
            p.write_bytes(b"replacement")
            with self.assertRaises(ValueError):
                verified(p, "1" * 64)

    def test_frame_ceil_and_wav_validation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "audio.wav"
            for n in [0, 1, 960, 961, 74981]:
                with wave.open(str(path), "wb") as f:
                    f.setparams((1, 2, 24000, 0, "NONE", ""))
                    f.writeframes(bytes(n * 2))
                if n == 0:
                    with self.assertRaises(ValueError):
                        read_audio(path)
                else:
                    self.assertEqual(read_audio(path)[2], (n + 959) // 960)
            path.write_bytes(path.read_bytes()[:-8])
            with self.assertRaises(ValueError):
                read_audio(path)


if __name__ == "__main__":
    unittest.main()
