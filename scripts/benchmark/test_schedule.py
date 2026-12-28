import unittest

import numpy as np

from schedule import summarize


class ProjectionTests(unittest.TestCase):
    def test_callback_can_precede_latest_producer_timestamp(self):
        times = np.array([[5000, 4000, 6000, 6500, 7500], [0, 8000, 8000, 8200, 8500]])
        result = summarize(times)
        self.assertEqual(result["starts_under_32ms"], 1)
        self.assertEqual(result["callback_to_start_p50"], 1)
        self.assertEqual(result["latch_p50"], 0.35)
        self.assertEqual(result["fit_and_compare_p50"], 0.65)
        self.assertEqual(result["comparable_offsets"], 1)
        self.assertEqual(result["producer_offset_p50"], 1.5)
        times[0, 3] = 5900
        with self.assertRaises(ValueError):
            summarize(times)

    def test_separate_episodes_and_no_acceptance_after_switch(self):
        from refresh import episodes

        trace = [
            "udp 1 1 2 100 205 1 false",
            "packet 15 2 0 100 14000 15000",
            "udp 20 20 23 100 205 2 false",
            "udp 30 30 42 100 204 3 false",
            "udp 60 60 60 100 205 4 true",
            "late 65 100",
            "udp 75 75 78 100 204 1 false",
            "udp 80 80 80 100 205 2 false",
        ]
        self.assertEqual(list(episodes(trace)), [(2, 40), (1, ""), (1, "")])
