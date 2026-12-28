import unittest

from fallback import summarize


class FallbackTest(unittest.TestCase):
    def setUp(self):
        self.phone = [(0, 9, 0, 0)]
        for n in range(1, 86):
            self.phone.append((n * 10, 1, n, 400))
            if n == 36:
                self.phone.append((361, 12, 36, 0))
            if n < 85:
                self.phone.append((n * 10 + 5, 2, n, 0))
        self.phone.extend([(860, 13, 85, 1), (1000, 13, 85, 2),
                           (1300, 14, 1, 0), (1500, 8, 85, 0),
                           (4000, 7, 86, 0), (5000, 15, 1, 4200)])
        # Relay times have a different origin from phone times.
        self.relay = [(1000, 6, 36, 204), (2000, 6, 84, 204),
                      (3000, 8, 2097152, 204), (53000, 8, 4200, 204)]
        self.matches = [(9000, 11000, 84), (13000, 15000, 84), (19000, 21000, 85),
                        (43000, 45000, 85), (59000, 61000, 86)]

    def test_first_appearances_and_reply(self):
        row = summarize(self.phone, self.relay, self.matches)
        self.assertEqual(row["last_udp_to_visible_ms"], 50)
        self.assertEqual(row["still_to_visible_ms"], 40)
        self.assertEqual(row["still_to_reply_ms"], 50)
        self.assertEqual(row["attempts"], 2)
        self.assertEqual(row["unmatched"], 0)

    def test_unseen_still_is_not_zero(self):
        row = summarize(self.phone, self.relay, self.matches[:2] + self.matches[-1:])
        self.assertIsNone(row["still_to_visible_ms"])
        self.assertEqual(row["last_udp_to_visible_ms"], 50)

    def test_rejected_keyframe_needs_a_second_still_and_rebuild(self):
        phone = self.phone[:-1] + [
            (4050, 16, 1, 0), (4100, 8, 86, 0), (4200, 10, 18, 0),
            (4500, 7, 87, 0), (5000, 15, 1, 4200)]
        relay = self.relay[:-1] + [(44000, 8, 2097152, 204), self.relay[-1]]
        with self.assertRaises(ValueError):
            summarize(phone, self.relay, self.matches)
        matches = self.matches + [(75000, 77000, 87)]
        row = summarize(phone, relay, matches)
        self.assertEqual(row["policy"], "reject")
        self.assertEqual(row["first_visible"], 87)
        self.assertEqual(row["last_udp_to_visible_ms"], 66)

    def test_reject_missing_or_ambiguous_evidence(self):
        for phone, relay, matches in [
            (self.phone, self.relay, self.matches[:-1]),
            (self.phone, self.relay, self.matches[::-1]),
            (self.phone[:-1], self.relay, self.matches),
            (self.phone, self.relay[1:], self.matches),
            (self.phone, self.relay[:-1], self.matches),
            (self.phone, self.relay[:-1] + [(53000, 8, 1000, 204)], self.matches),
            (self.phone + [(9000, 14, 1, 0)], self.relay, self.matches),
        ]:
            with self.assertRaises(ValueError):
                summarize(phone, relay, matches)
