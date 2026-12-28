import tempfile
import unittest
from pathlib import Path

import numpy as np
from contention import windows


class PressureTests(unittest.TestCase):
    def test_units_and_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            np.savetxt(
                path / "epoch", [[100000000, 0], [200000000, 100000000]], fmt="%d"
            )
            samples = np.zeros((45, 10))
            samples[:, 0] = np.arange(45) * 1000
            samples[:, 8] = np.arange(45) * 250000
            np.savetxt(path / "pressure", samples)
            np.savetxt(path / "hitch", [[5099, 49, 2], [5100, 52, 3]])
            np.savetxt(path / "age.csv", [[1, 1, 123, 1, 1, 5000]], delimiter=",")
            rows = list(windows(path))
            self.assertEqual(len(rows), 9)
            self.assertEqual(rows[0]["cpu_some_pct"], 25)
            self.assertEqual(rows[0]["matched"], 0)
            self.assertEqual(rows[0]["over50"], 0)
            self.assertEqual(rows[1]["age_ms_p50"], 123)
            self.assertEqual(rows[1]["over50"], 1)
            samples[1:5, 8] = -1
            np.savetxt(path / "pressure", samples)
            with self.assertRaises(ValueError):
                list(windows(path))
