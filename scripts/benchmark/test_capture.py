import unittest

from capture import split


class CaptureTimingTests(unittest.TestCase):
    def test_matched_completed_pictures(self):
        trace = [
            "output 42 99 1000",
            "udp 0 90 100000 100100",
            "input 100 125 125000",
            "output 125000 136 1100",
            "udp 1 120 137000 137200",
            "input 100 144 144000",
            "output 144000 157 1100",
            "udp 2 142 158000 158200",
            "input 160 177 177000",
            "output 90000 188 1100",
            "udp 3 175 189000 189200",
        ]
        result = split(trace, {100, 160})
        self.assertEqual(result["pictures"], 1)
        self.assertEqual(result["replay_to_pump_p50"], 42)
        self.assertEqual(result["pump_to_encoder_p50"], 2)
        self.assertEqual(result["encode_p50"], 13)
        self.assertEqual(result["replay_to_output_p50"], 57)
        with self.assertRaises(ValueError):
            split(trace, {160})
