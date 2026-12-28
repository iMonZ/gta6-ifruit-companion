import unittest

from replay_groups import summarize_groups


class ReplayGroupsTest(unittest.TestCase):
    def setUp(self):
        common = dict(
            control=0, setup=70, deferred=1, epoch_change_ns=0,
            clocks=[[0, 20000, 10]] * 6, jpeg=[[-40, 0]],
            avc=[[1, 0, 100], [2, 1000, 10000], [3, 16960, 5000]],
            relay=[[100000, 5, 1, 100], [102000, 6, 1, 204],
                   [1000000, 5, 2, 10000], [1002000, 6, 2, 204],
                   [17000000, 5, 3, 5000], [17003000, 6, 3, 204]],
        )
        self.traces = {
            "a": dict(common, observations=[[1090000, 1110000, 1000, 50]]),
            "b": dict(common, observations=[[x, x, 1000, 50] for x in (1100000, 1200000, 1300000)]),
        }
        self.plan = [dict(profile="base", phone="Fold7", trial=x) for x in self.traces]

    def test_equal_weight_and_payload_boundaries(self):
        hud = [dict(trial="a", frame_ms="10")] + [dict(trial="b", frame_ms="30")] * 3
        row, = summarize_groups(self.traces, self.plan, hud)
        self.assertEqual(row["readout_ms"], 20)
        self.assertEqual(row["age_median_ms"], 150)
        self.assertEqual(row["mbit_s"], 0.005)
        self.assertEqual(row["accepted"], 6)

    def test_low_coverage_or_missing_readout(self):
        self.traces["b"]["observations"][-1][-1] = 0
        row, = summarize_groups(self.traces, self.plan, [])
        self.assertIsNone(row["age_median_ms"])
        self.assertIsNone(row["readout_ms"])
        self.assertEqual(row["matched"], 3)

    def test_incomplete_or_duplicate_plan(self):
        with self.assertRaises(ValueError):
            list(summarize_groups({}, [], []))
        for plan in (self.plan[:1], self.plan * 2):
            with self.assertRaises(ValueError):
                list(summarize_groups(self.traces, plan, []))
