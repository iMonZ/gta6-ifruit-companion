import copy
import csv
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import build_pack_probe
from camera_pack import arrival_pauses, compare


DOCS = Path(__file__).resolve().parents[2] / 'docs'


class CameraPackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(DOCS / 'camera-pack-live.json.gz', 'rt') as stream:
            cls.traces = json.load(stream)

    def test_pause_thresholds_and_clock_offsets(self):
        # The first arrival interval is exactly 250 ms. Only the next counts.
        # Include a 250 ms publication span delivered in exactly 100 ms.
        rows = [(0, 0, 0), (100_000, 250_000, 0), (200_000, 500_001, 0),
                (450_000, 600_001, 0), (900_000, 900_000, 0)]
        expected = dict(arrival_gaps=2, source_within100=1, burst_after_gap=1)
        self.assertEqual(arrival_pauses(rows), expected)
        self.assertEqual(arrival_pauses([(s + 50_000_000, t + 100, -1)
                                         for s, t, _ in rows]), expected)
        rows[3] = (450_000, 600_002, 0)
        self.assertEqual(arrival_pauses(rows)['burst_after_gap'], 0)

    def test_all_live_pairs(self):
        with (DOCS / 'camera-pack-live.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 8)
        actual = [{k: str(v) for k, v in row.items()} for row in compare(reversed(self.traces))]
        self.assertEqual(rows, actual)

    def test_reject_missing_or_duplicate_viewer(self):
        for invalid in (self.traces[:-1], self.traces + self.traces[:1]):
            with self.assertRaises(ValueError):
                list(compare(invalid))

    def test_reject_wrong_mode_size_and_order(self):
        traces = copy.deepcopy(self.traces)
        packed = next(r for r in traces if r['mode'] == 'pack')
        count, size, runs, saved = packed['bytes']
        for values in ([count, size, 0, 0], [count, size, runs, 1], [count + 1, size, runs, saved],
                       [count, size, runs, size], [count, 46 * count, runs, saved],
                       [count, size, count + 1, saved]):
            packed['bytes'] = values
            with self.assertRaises(ValueError):
                list(compare(traces))
        packed['bytes'] = [count, size, runs, saved]
        packed['commands'] += 1
        with self.assertRaises(ValueError):
            list(compare(traces))

    def test_preview_build_is_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / 'preview'
            build_pack_probe.prepare(dest)
            self.assertNotIn("KEYSTORE", (dest / "build.sh").read_text())
            self.assertIn('--debug-mode --rename-manifest-package com.gta6.ifruit.preview',
                          (dest / 'build.sh').read_text())
            app = dest / 'src/com/gta6/ifruit'
            self.assertIn('!control && endpoint.pinned()', (app / 'MjpegStream.java').read_text())
            self.assertIn('payload += frame.length', (app / 'ClipQueue.java').read_text())
