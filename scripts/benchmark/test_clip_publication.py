import csv
import gzip
import json
from pathlib import Path
import unittest

from clip_publication import compare


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.source = [0]
        for i in range(1, 61):
            self.source.append(self.source[-1] + 31_111 + i * 271)
        # First picture is the one on screen at Record, independent of the source clock.
        self.movie = [0] + [v - 10_000 + (i % 11) - 5 for i, v in enumerate(self.source)
                            if i and not 11 <= i <= 18]

    def test_counts_only_between_matched_endpoints(self):
        result = compare(self.source, self.movie)
        self.assertEqual(result['matched'], len(self.movie) - 1)
        pause, = result['pauses']
        self.assertEqual(pause['between'], 8)
        self.assertEqual(pause['start_us'], self.movie[10])
        self.assertEqual(pause['max_source_us'], self.source[19] - self.source[18])
        # A source time absent from the observer is not evidence of zero production.
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            compare(self.source[:10] + self.source[11:], self.movie)

    def test_rejects_ambiguous_repeated_and_unrelated_tracks(self):
        for source in [self.source + [t + 3000000 for t in self.source],
                       sorted(self.source + [self.source[3]]),
                       list(range(0, 4000000, 32000))]:
            with self.assertRaises(ValueError):
                compare(source, self.movie)
        with self.assertRaises(ValueError):
            compare(self.source, self.movie[:8])

    def test_exact_threshold_and_small_clock_correction(self):
        # Shift the later timeline so this interval is exactly 250 ms.
        delta = self.movie[11] - self.movie[10] - 250_000
        src = self.source[:11] + [t - delta for t in self.source[19:]]
        movie = self.movie[:11] + [t - delta for t in self.movie[11:]]
        movie[5] += 800
        result = compare(src, movie)
        self.assertEqual(result['matched'], len(movie) - 2)
        self.assertEqual(result['pauses'], [])

    def test_first_picture_cannot_anchor_a_pause(self):
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            compare(self.source, [0] + self.movie[10:])

    def test_live_results_match_the_handset_exports(self):
        docs = Path(__file__).resolve().parents[2] / 'docs'
        data = json.loads(gzip.decompress((docs / 'camera-seek-54.json.gz').read_bytes()))
        with (docs / 'camera-seek-54.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 10)
        self.assertEqual(sum(int(r['frames']) for r in rows), 1727)
        self.assertEqual(set(data), {'PengVIn', 'Vodka'})
        expected = {('PengVIn', 'Fold7'): (251, [6]), ('PengVIn', 'REDMAGIC'): (203, []),
                    ('Vodka', 'Fold7'): (228, [15, 12]), ('Vodka', 'REDMAGIC'): (133, [19, 12, 11])}
        for (runner, phone), (count, between) in expected.items():
            row, = (r for r in rows if (r['runner'], r['viewer']) == (runner, phone))
            pts = data[runner]['tracks'][phone]
            self.assertEqual(len(pts), int(row['frames']))
            self.assertAlmostEqual(max(b - a for a, b in zip(pts, pts[1:])) / 1000,
                                   float(row['max_ms']), delta=.0051)
            result = compare(data[runner]['published_us'], pts)
            self.assertEqual(result['matched'], count)
            self.assertEqual(len(result['pauses']), int(row['over250']))
            self.assertEqual([p['between'] for p in result['pauses']], between)
