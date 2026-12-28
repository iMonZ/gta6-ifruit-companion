import unittest

from bunching import spacing, summarize


class SpacingTests(unittest.TestCase):
    def test_same_clocks_only_and_consecutive_sequences(self):
        codec = {"udp": [(n, 0, n * 40_000, 0) for n in (1, 2, 3, 4, 5)]}
        relay = {
            "packet": [
                (0, n, 0, 0, 10**14 + t, 0)
                for n, t in [(1, 105), (1, 100), (2, 5100), (4, 80000), (5, 79999)]
            ]
        }
        self.assertEqual(spacing(codec, relay), [(40_000, 5000), (40_000, -1)])

    def test_filter_sender_bursts_and_separate_reordering(self):
        result = summarize(
            [(19_999, 1), (20_000, 10_000), (40_000, -1), (30_000, 10_001)]
        )
        self.assertEqual(result["spaced_pairs"], 3)
        self.assertEqual(result["reordered"], 1)
        self.assertEqual(result["bunched"], 1)

    def test_reject_reused_sequence(self):
        with self.assertRaises(ValueError):
            spacing({"udp": [(1, 0, 1, 2), (1, 0, 3, 4)]}, {"packet": []})
