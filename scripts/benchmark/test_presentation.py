import unittest

import numpy as np

from presentation import summarize


class PresentationTests(unittest.TestCase):
    def test_repeat_is_not_a_new_upload(self):
        result = summarize(np.array([[0, 5, 5, 4, 2], [1, 5, 5, 6, 1], [2, 5, 6, 4, 90]]))
        self.assertEqual(result["newer_at_submit"], 1)
        self.assertEqual(result["changed_since_last_submit"], 1)
        self.assertEqual(result["prepare_p50_us"], 2)
        self.assertEqual(result["changed_prepare_p50_us"], 90)

    def test_no_preceding_sample(self):
        result = summarize(np.array([[0, 6, 7, 12, 3]]))
        self.assertEqual(result["newer_at_submit"], 1)
        self.assertEqual(result["changed_prepare_p95_us"], "")
