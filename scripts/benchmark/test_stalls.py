import unittest

import numpy as np
from stalls import script


class ScriptTests(unittest.TestCase):
    def test_partial_overlap_and_migration(self):
        ticks = np.array(
            [
                [100000, 77, 1, 3000],
                [200000, 26, 1, 7000],
                [300001, 56, 2, 90000],
                [350001, 71, 2, 91000],
            ]
        )
        frames = np.array([[192, 89], [211, 60], [290, 49]])
        row = script(ticks, [200000, 300001], frames)
        self.assertEqual(row["over50"], 2)
        self.assertEqual(row["over100"], 1)
        self.assertEqual(row["with_arrival"], 1)
        self.assertEqual(row["with_host_gap"], 1)
        self.assertEqual(row["slow_thread_ms_max"], 4)
        self.assertEqual(row["slow_work_us_max"], 77)

    def test_clock_reversal(self):
        with self.assertRaises(ValueError):
            script(np.array([[10, 1, 1, 2], [5, 2, 1, 3]]), [], np.empty((0, 2)))
