import tempfile
import unittest
from pathlib import Path

try:
    import cv2
except ModuleNotFoundError as error:
    if error.name != "cv2":
        raise
    raise unittest.SkipTest("Picture tracking needs OpenCV") from error

import numpy as np

from gyro_picture import measure, translation


class PictureTest(unittest.TestCase):
    def setUp(self):
        cv2.setNumThreads(1)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.trial = dict(start=0, end=600000, route=3, label="hold", commands=15, late_ms=.2)
        self.frames = []
        rng = np.random.default_rng(29)
        tile = rng.integers(0, 256, (512, 512), dtype=np.uint8)
        for i in range(17):
            # Move right one pixel per step, then return. A fixed reticle
            # and a moving lower panel should not affect measured travel.
            frame = rng.integers(0, 256, (1024, 512), dtype=np.uint8)
            frame[:512] = np.roll(tile, min(i, 16 - i), axis=1)
            frame[200:312, 200:312] = tile[200:312, 200:312]
            t = i * 40000
            self.frames.append(dict(arrival_us=t, published_us=t + 1, route=3))
            self.assertTrue(cv2.imwrite(str(self.root / f"{t}.jpg"), frame))

    def test_return_to_origin(self):
        result = measure(self.root, self.frames, self.trial, delay_us=40000)
        self.assertEqual(result["frames"], 15)
        self.assertAlmostEqual(result["path_px"], 14, delta=.15)
        self.assertAlmostEqual(result["dx_px"], 0, delta=.1)
        self.assertAlmostEqual(result["dy_px"], 0, delta=.1)

    def test_invalid_recording(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            measure(self.root, self.frames[7:], self.trial)
        with self.assertRaisesRegex(ValueError, "Discontinuous"):
            measure(self.root, self.frames[:6] + self.frames[10:], self.trial)
        self.frames[8]["published_us"] = self.frames[7]["published_us"]
        with self.assertRaisesRegex(ValueError, "publication"):
            measure(self.root, self.frames, self.trial)
        self.frames[8]["route"] += 1
        with self.assertRaisesRegex(ValueError, "route"):
            measure(self.root, self.frames, self.trial)
        blank = np.zeros((512, 512), dtype=np.uint8)
        with self.assertRaisesRegex(ValueError, "detail"):
            translation(blank, blank)


if __name__ == "__main__":
    unittest.main()
