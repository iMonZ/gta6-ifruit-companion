from pathlib import Path
import tempfile
import unittest

import numpy as np

from pacing import admission, arrivals, peak, verify_hud


class PacingTests(unittest.TestCase):
    def test_kernel_arrival_window_is_half_open(self):
        self.assertEqual(peak([300, 50, 50, 299]), 3)
        self.assertEqual(peak([]), 0)

    def test_packet_density_excludes_missing_and_repeated_fragments(self):
        relay = {
            "complete": [(10, 1, 0, 10500)],
            "packet": [(10, 1, i, 0, 210 * i, 0) for i in range(10)],
        }
        self.assertEqual(arrivals(relay)["packets_250us_p50"], 2)
        relay["packet"].pop()
        self.assertEqual(arrivals(relay)["large"], 0)
        relay["packet"].append(relay["packet"][0])
        self.assertEqual(arrivals(relay)["large"], 0)

    def test_digit_reference_rejects_an_inconsistent_frame_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trial = root / "pg-test"
            trial.mkdir()
            templates = np.repeat(np.arange(10)[:, None] * 28, 42, axis=1)
            np.savetxt(root / "templates", templates)
            sample = np.r_[5, templates[[6, 0, 1, 6, 7]].flatten()]
            np.savetxt(trial / "digits", [sample], fmt="%d")
            (trial / "hud.txt").write_text("5 60 16.7\n")
            verify_hud(root)
            (trial / "hud.txt").write_text("5 60 16.6\n")
            with self.assertRaises(ValueError):
                verify_hud(root)

    def test_simulated_deferrals_in_control_do_not_count(self):
        samples = np.array([[0, 20, 0, 1, 0, 1], [10, 21, 1, 1, 0, 0]])
        self.assertEqual(admission(samples)["deferred"], 0)
        samples[0, 4] = 1
        with self.assertRaises(ValueError):
            admission(samples)
        samples[1, 4] = 1
        self.assertEqual(admission(samples)["deferred"], 1)
        self.assertEqual(admission(samples)["two_or_more"], 1)
