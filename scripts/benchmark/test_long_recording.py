import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest

from long_recording import analyze, desktop, write

DOCS = Path(__file__).resolve().parents[2] / 'docs'


def example():
    pts = [0, 250_000, 60_000_000, 60_250_001, 120_000_000, 180_000_000]
    return dict(pts_us=pts, duration_us=180_100_000, differences=[3073] * 5)


class LongRecordingTests(unittest.TestCase):
    def test_boundaries(self):
        rows = analyze({'test': example()})
        self.assertEqual([r['changed_pairs'] for r in rows], [1, 1, 1])
        self.assertEqual([r['frames'] for r in rows], [2, 2, 2])
        self.assertEqual([r['pauses'] for r in rows], [0, 2, 2])
        self.assertEqual(rows[-1]['end_s'], 180.1)

    def test_reject_boundary_only_movement(self):
        take = example()
        take['differences'][2] = 3072
        with self.assertRaisesRegex(ValueError, 'no confirmed movement in interval 2'):
            analyze({'test': take})

    def test_reject_invalid_and_incomplete_timelines(self):
        for field, position, value in [('pts_us', 1, 0), ('pts_us', -1, 179_999_999),
                                       ('pts_us', -1, 181_000_000), ('differences', 1, -1)]:
            with self.subTest(field=field, position=position, value=value):
                take = example()
                take[field][position] = value
                with self.assertRaises(ValueError):
                    analyze({'test': take})
        take = example()
        take['differences'].pop()
        with self.assertRaises(ValueError):
            analyze({'test': take})

    def test_desktop_boundaries_and_missing_intervals(self):
        header = 'arrival_us,route,published_us,bytes\n'
        trace = desktop(io.StringIO(header + '0,5,1,1\n250000,5,3,1\n'), 0, 180_000_000, 5)
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            analyze({'test': dict(example(), desktop=trace)})
        with self.assertRaisesRegex(ValueError, 'camera changed'):
            desktop(io.StringIO(header + '1,6,1,100\n'), 0, 180_000_000, 5)
        trace['pictures'] = [[t, 10_000] for t in range(0, 180_000_000, 250_000)]
        trace['pictures'].pop(239)  # One gap ending at the minute boundary.
        rows = analyze({'test': dict(example(), desktop=trace)})
        self.assertEqual([r['local_pauses'] for r in rows], [0, 1, 0])
        self.assertEqual(rows[1]['local_max_ms'], 500)

    def test_report(self):
        with gzip.open(DOCS / 'long-recording.json.gz') as stream:
            data = json.load(stream)
        self.assertEqual(set(data), {'Fold7-57', 'REDMAGIC-58', 'Fold7-58'})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'measurements.csv'
            write(path, analyze(data))
            self.assertEqual(path.read_bytes(), (DOCS / 'long-recording.csv').read_bytes())
