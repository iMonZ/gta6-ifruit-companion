import gzip
import json
from pathlib import Path
import tempfile
import unittest

import build_copy_probe

from copy_resume import compare, cross_check, predict, read_copy, verify


def archive(study):
    path = Path(__file__).resolve().parents[2] / 'docs' / f'camera-{study}.json.gz'
    return json.loads(gzip.decompress(path.read_bytes()))


class CopyResumeTests(unittest.TestCase):
    def setUp(self):
        self.lines = ['cut 3 2 501', 'resume 3 2', 'copy 0 5 100005 200005', 'copy 3 300005 400005']
        self.source = [5, 100005, 200005, 300005, 400005]
        self.pts = [0, 100000, 200000, 300000, 400000]

    def test_requires_one_matching_continuation_and_ordered_samples(self):
        cut, copy = read_copy(self.lines)
        self.assertEqual(cut, [3, 2, 501])
        self.assertEqual(copy, self.source)
        for lines in [self.lines[1:], self.lines[:-1], self.lines + [self.lines[1]],
                      self.lines[:1] + ['resume 3 3'] + self.lines[2:],
                      self.lines[:3] + ['copy 4 300005 400005'],
                      self.lines[:3] + ['copy 3 200005 400005'],
                      self.lines[1::-1] + self.lines[2:]]:
            with self.assertRaises(ValueError):
                read_copy(lines)

    def test_matches_packet_timing_and_counts_intervening_pictures(self):
        phone = [0, 50000, 450000]
        selected = [(5, 50000), (400005, 450000)]
        result = compare(phone, selected, self.pts, self.source)
        self.assertEqual(result['gaps'], [{'start_us': 50000, 'gap_us': 400000, 'interior': 3}])
        for track in (self.pts[:-1], self.pts[:2] + [201000] + self.pts[3:], [0] * 5):
            with self.assertRaises(ValueError):
                compare(phone, selected, track, self.source)
        with self.assertRaises(ValueError):
            compare(phone, selected[1:], self.pts, self.source)

    def test_clock_hypotheses_are_distinct_and_track_wide(self):
        # At 90 kHz a nine tick longer duration is adjusted by -99 us
        # with truncation toward zero. Nine ticks shorter gives +100 us.
        self.assertEqual(predict([0, 40000, 80100], 'uniform'), [0, 40000, 80000])
        self.assertEqual(predict([0, 40000, 79900], 'uniform'), [0, 40000, 79900])
        self.assertEqual(predict([0, 40000, 80100], 'direct'), [0, 40000, 80100])
        self.assertEqual(predict([0, 40000, 80400], 'uniform'), [0, 40000, 80400])
        for track in [[1, 40000], [0, 0], [0, 60000, 50000]]:
            with self.assertRaises(ValueError):
                predict(track, 'direct')
        with self.assertRaises(ValueError):
            predict([0, 40000], 'unknown')

    def test_initial_still_has_no_publication_time(self):
        result = compare([0, 260000, 510000], [(5, 260000), (250005, 510000)],
                         self.pts, self.source)
        self.assertEqual(result['gaps'], [{'start_us': 0, 'gap_us': 260000, 'interior': None}])

    def test_independent_observer_checks_incomplete_jpeg(self):
        cut = [3, 2, 501]
        desktop = [(5, 330), (40005, 304), (300005, 501), (400005, 603)]
        self.assertEqual(cross_check(desktop, self.source, cut), dict(matched=3, extra=1))
        for observations in [[], desktop[:2], desktop + [(300005, 999)], [(300005, 502)]]:
            with self.assertRaises(ValueError):
                cross_check(observations, self.source, cut)

    def test_same_clocks_on_earlier_recordings(self):
        count = 0
        for name in ('timeline', 'timeline-followup', 'readback', 'writes', 'framing'):
            for run in archive(name):
                clock = {'Fold7': 'direct', 'REDMAGIC': 'uniform'}[run['handset']]
                selected = [0] + [t for _, _, t in run['rows'] if t >= 0]
                with self.subTest(name=name, take=run['take'], handset=run['handset']):
                    self.assertEqual(predict(selected, clock), run['times'])
                count += 1
        self.assertEqual(count, 32)

    def test_interrupted_copies_in_both_games(self):
        # First run on each handset determined its clock. Keep it fixed for Vodka.
        expected = {
            ('PengVIn', 'Fold7'): (494, 493, 908, 6, 51, 6, 6, [0, 0], 23, 56),
            ('PengVIn', 'REDMAGIC'): (473, 472, 946, 0, 0, 108, 103, [5, 7], 0, 55),
            ('Vodka', 'Fold7'): (431, 430, 709, 6, 37, 6, 6, [0, 0], 14, 1022),
            ('Vodka', 'REDMAGIC'): (423, 422, 610, 9, 54, 82, 64, [1, 30], 21, 831),
        }
        for run in archive('resume-live'):
            key = run['runner'], run['phone_model']
            with self.subTest(pair=key):
                result = verify(run)
                self.assertEqual(result['matched'], len(run['pc']))
                self.assertEqual(run['pc_file']['gaps'], [])
                gaps = result['gaps']
                self.assertTrue(all(gap['interior'] for gap in gaps))
                self.assertEqual(sum(g['also_received'] for g in gaps), int(key == ('Vodka', 'REDMAGIC')))
                self.assertEqual(sum(g['arrival_span_us'] > 250_000 for g in gaps),
                                 int(key == ('PengVIn', 'Fold7')))
                self.assertEqual((*run['resume'], len(run['phone']), len(gaps),
                                  sum(g['interior'] for g in gaps), result['phone_error_us'],
                                  result['pc_error_us'], result['pc_over15'],
                                  result['arrival_gaps'], result['extra']), expected.pop(key))
        self.assertFalse(expected)

    def test_rejects_changed_retry_and_single_tick_on_real_track(self):
        run = archive('resume-live')[-1]
        with self.assertRaises(ValueError):
            verify(dict(run, resume=[0, len(run['pc'])]))
        run['pc'][run['cut'][0]] += 11
        with self.assertRaisesRegex(ValueError, 'predicted'):
            verify(run)

    def test_overlay_prepares_fresh_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            preview = Path(tmp) / 'preview'
            build_copy_probe.prepare(preview)
            source = (preview / 'src/com/gta6/ifruit/SourceCopy.java').read_text()
            self.assertIn('complete >= remaining', source)
            self.assertIn('length / 2', source)
            self.assertIn('com.gta6.ifruit.preview', (preview / 'build.sh').read_text())
            with self.assertRaises(FileExistsError):
                build_copy_probe.prepare(preview)
