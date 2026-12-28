import unittest

from feedback import summarize


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        # Phone/host times in microseconds with deliberately disjoint origins.
        self.phone = [[0, 1, 1, 200], [100, 2, 1, 0],
                      [20000, 0, 1, 0], [20100, 3, 1, 205],
                      [40000, 1, 2, 300], [40100, 2, 2, 240],
                      [60000, 0, 2, 1], [60100, 3, 2, 204],
                      [80000, 1, 3, 100], [80100, 2, 3, 280],
                      [330000, 0, 3, 2], [330100, 3, 3, 204],
                      [360000, 1, 4, 150], [360200, 2, 4, 560]]
        self.receiver = [[10, "frame", 2097152], [121, "avc", 300], [162, "avc", 100]]
        self.host = [[11000, 5, 1, 200], [11500, 6, 1, 205],
                     [51000, 5, 2, 300], [51500, 6, 2, 204],
                     [91000, 5, 3, 100], [91500, 6, 3, 204]]

    def test_disjoint_clocks_and_separate_tail(self):
        report = summarize(self.phone, self.host, self.receiver)
        self.assertEqual(report['first_extra_ms'], 200)
        self.assertEqual(report['first_accepted'], 2)
        self.assertEqual(report['accepted_reads'], 2)
        self.assertEqual(report['over250'], 1)
        self.assertEqual(report['transition_ms'], 111)
        self.assertEqual(report['receiver_max_ms'], 41)
        self.assertEqual(report['feedback_max_ms'], 250.1)
        self.assertEqual(report['relay_max_ms'], .5)
        self.assertEqual(report['return_extra_ms'], 230)
        self.assertEqual(report['forward_extra_ms'], 0)
        self.assertEqual(report, summarize(self.phone, [[t + 10**12, *row] for t, *row in self.host], self.receiver))

    def test_fail_closed_on_bad_join(self):
        for change in ([94000, 5, 3, 100], [93000, 6, 4, 204], [94000, 5, 4, 99]):
            with self.assertRaises(ValueError):
                summarize(self.phone, self.host + [change], self.receiver)
        with self.assertRaises(ValueError):
            summarize(self.phone, self.host, self.receiver[:-1])
        self.host[-1][-1] = 205
        with self.assertRaises(ValueError):
            summarize(self.phone, self.host, self.receiver)
