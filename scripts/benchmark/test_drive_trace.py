import unittest

from drive_trace import Fix, fixes, moving


def poll(t, ttl=3000, native="10", ground="8", rtt=2, vehicle="1"):
    return dict(t_ms=str(t), rtt_ms=str(rtt), remaining_ms=str(ttl), vehicle=vehicle,
                vehicle_mps=native, ground_mps=ground)


class DriveTraceTests(unittest.TestCase):
    def test_repeated_polls_use_shortest_round_trip(self):
        rows = [poll(100, rtt=12), poll(207, ttl=2900), poll(300, ttl=2801, rtt=9),
                poll(600, native="6")]
        self.assertEqual(list(moving(fixes(rows))), [(600, 8, 8)])

    def test_expiry_exit_missing_speed_and_slow_reads_break_intervals(self):
        for gap in [poll(500, ttl=0), poll(500, ttl=3001), poll(500, vehicle="0"),
                    poll(500, native=""), poll(500, native="nan"),
                    poll(500, native="151"), poll(500, rtt=31)]:
            with self.subTest(gap=gap):
                self.assertEqual(list(moving(fixes([poll(0), gap, poll(1000)]))), [])

    def test_first_fix_does_not_need_ground_speed(self):
        rows = [poll(50, ground=""), poll(500), poll(950, ground="inf"), poll(1400, ground="-1")]
        self.assertEqual(list(moving(fixes(rows))), [(500, 10, 8)])

    def test_rejects_time_reversal(self):
        with self.assertRaises(ValueError):
            list(fixes([poll(100), poll(90)]))

    def test_interval_and_motion_limits(self):
        for duration, count in [(249, 0), (250, 1), (1200, 1), (1201, 0)]:
            a, b = Fix(0, 1, 6, None), Fix(duration, 1, 0, 1)
            self.assertEqual(len(list(moving([a, b]))), count)
        self.assertEqual(list(moving([Fix(0, 1, 2, 2), Fix(500, 1, 2, 2)])), [])
