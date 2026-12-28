import unittest

from recovery import summarize


class RecoveryTests(unittest.TestCase):
    def test_distinguishes_replaced_and_rejected_pictures(self):
        lines = [
            "hold 100 5",
            "complete 110000 6 1000 30",
            "complete 150000 7 1040 30",
            "resume 193 5",
            "udp 193 193 196 30 205 7 true",
            "udp 241 241 245 90 204 8 false",
            "hold 300 9",
            "complete 310000 10 1200 30",
            "complete 350000 11 1240 30",
            "resume 393 9",
            "udp 393 393 395 30 204 10 false",
            "udp 395 395 398 30 204 11 false",
            "hold 500 12",
            "resume 593 12",
        ]
        old, new, incomplete = summarize(lines)
        self.assertEqual(old["completed_before_resume"], 2)
        self.assertEqual(old["skipped_complete"], 1)
        self.assertEqual(old["refreshes"], 1)
        self.assertEqual(old["after_resume_ms"], 52)
        self.assertEqual(new["skipped_complete"], 0)
        self.assertEqual(new["after_resume_ms"], 2)
        self.assertEqual(incomplete["first_accepted_ms"], "")
        with self.assertRaises(ValueError):
            list(summarize(lines[:-1]))
