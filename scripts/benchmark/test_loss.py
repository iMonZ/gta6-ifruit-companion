import unittest

from loss import episodes


def reply(n, code, stamp):
    return (0, 0, stamp, 100, code, n, False)


class LossTests(unittest.TestCase):
    def test_rejection_and_missing_acceptance(self):
        trials = [(3, 0), (5, 1), (8, 0), (10, 1), (14, 0), (16, 1)]
        records = [
            reply(2, 204, 100),
            reply(4, 205, 180),
            reply(6, 205, 260),
            reply(7, 204, 300),
            reply(9, 205, 390),
            reply(17, 204, 690),
        ]
        first, incomplete, truncated = episodes(trials, records)
        self.assertEqual(first["refresh_replies"], 2)
        self.assertEqual(first["accept_gap_ms"], 200)
        self.assertEqual(first["negative_to_accept_ms"], 120)
        self.assertEqual(incomplete["accepted"], "")
        self.assertEqual(truncated["accept_gap_ms"], "")
        self.assertEqual(truncated["negative_to_accept_ms"], "")

    def test_fault_must_be_verifiable(self):
        with self.assertRaises(ValueError):
            list(episodes([(5, 0)], []))
        for seq in (3, 5, 1):
            with self.assertRaises(ValueError):
                list(episodes([(3, 0), (5, 1)], [reply(2, 204, 1), reply(seq, 204, 2)]))
