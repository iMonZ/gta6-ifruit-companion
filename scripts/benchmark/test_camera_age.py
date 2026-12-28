import unittest

from camera_age import measure


class ViewfinderAge(unittest.TestCase):
    # The handset clock is 100 ms ahead of the desktop.
    clocks = [(t, t + 10_000, t + 100_000)
              for t in (0, 10_000, 20_000, 30_000, 500_000, 510_000, 520_000, 530_000)]
    frames = [(0, 150_000), (400_000, 550_000), (470_000, 610_000)]

    def test_freeze_keeps_aging_until_next_handoff(self):
        r = measure(self.frames, self.clocks, 50_000, 500_000)
        self.assertEqual(r["age_p95_ms"], 420)
        self.assertEqual(r["age_max_ms"], 440)
        self.assertEqual(r["age_over250_pct"], 42.22)
        self.assertEqual(r["min_rtt_ms"], 10)
        self.assertEqual(r["offset_change_ms"], 0)

    def test_rejects_lost_prefix_reconnect_and_wrong_clock(self):
        for frames in (self.frames[1:], self.frames[:-1], self.frames[::-1],
                       [(0, 150_000), (500_000, 550_000), (510_000, 610_000)]):
            with self.assertRaises(ValueError):
                measure(frames, self.clocks, 50_000, 500_000)

    def test_missing_and_disordered_probes(self):
        for clocks in (self.clocks[1:], self.clocks[::-1], self.clocks[:4] * 2):
            with self.assertRaises(ValueError):
                measure(self.frames, clocks, 50_000, 500_000)
