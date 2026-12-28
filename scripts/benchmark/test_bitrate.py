import unittest

import numpy as np

from bitrate import bursts, compositor, queue, rates


class BitrateTests(unittest.TestCase):
    def test_count_key_fragments_and_backoff(self):
        rows = np.array([[0, 1800000, 1, 34801, 1, 1], [40000, 1500000, 0, 8032, 1, 1]])
        result = rates(rows)
        self.assertEqual(result["key_datagrams_p50"], 31)
        self.assertEqual(result["changes"], 1)
        self.assertEqual(result["over_budget"], 1)
        rows[1, 5] = 0
        with self.assertRaises(ValueError):
            rates(rows)

    def test_key_burst_requires_complete_matching_packets(self):
        rows = np.array([[4000, 1800000, 1, 1200, 1, 1]])
        codec = ["output 4000 10 1180", "udp 3 9 10000 12500", "udp 4 15 16000 18000"]
        relay = {
            "complete": [[15, 3, 9, 1200]],
            "packet": [[15, 3, 1, 80, 15000, 15100], [14, 3, 0, 1200, 14000, 14100]],
        }
        result = bursts(rows, codec, relay)
        self.assertEqual(result["key_write_ms_p50"], 2.5)
        self.assertEqual(result["key_arrival_span_ms_p50"], 1.0)
        relay["packet"].pop()
        self.assertEqual(bursts(rows, codec, relay)["key_receipts"], 0)

    def test_ambiguous_app_slices_are_excluded(self):
        rows = np.array([[1, 9, 24, 38, 1, 0], [8, 13, 41, 55, 1, 0]])
        rows[:, :4] *= 1000000
        phases = compositor(rows, {4: 33, 8: 50, 10: 52})
        self.assertEqual(phases["matches"], 2)
        self.assertEqual(phases["pump_minus_present_p50"], -4)

    def test_calibration_outside_host_window(self):
        rows = np.array([[1, 4, 1700, 50, 20, 9], [5, 5, 8000, 20, 20, 3000]])
        result = queue(rows)
        self.assertEqual(result["calibrated"], 1)
        self.assertEqual(result["submit_to_copy_ms_p50"], 1.7)
