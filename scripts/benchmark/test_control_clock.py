import copy
import json
from pathlib import Path
import tempfile
import unittest

from control_archive import normalize, routes, session
from control_clock import aggregate, bounds, compare
from control_response import write
from test_control_response import sample

DOCS = Path(__file__).resolve().parents[2] / 'docs'


def capture():
    probes = [[a, a + 500, a + 10200] for a in
              [*range(0, 8000, 1000), *range(500000, 508000, 1000)]]
    start = dict(sample(), observer=[9, 0])
    end = dict(sample(300, 2, 0), observer=[0, 1])
    return dict(clocks=probes, taps=[start, end], arrivals=[[2, 170000], [3, 390000]])


class ClockTest(unittest.TestCase):
    def test_envelope_and_independent_observer(self):
        block = capture()
        self.assertEqual(bounds(block['clocks']), (8700, 11200))
        rows = compare({'test': [block]})
        self.assertEqual(rows[0]['local_ms'], 79.95)
        self.assertEqual(rows[0]['error_ms'], 2.25)
        # Parallel subscribers can receive a matching picture in either order.
        self.assertEqual(rows[1]['draw_minus_local_ms'], -5.95)
        self.assertNotIn('block_median', aggregate(rows)[0])

    def test_reject_clock_changes(self):
        probes = capture()['clocks']
        for invalid in (probes[1:], probes[::-1], probes[:8] + probes[:8],
                        probes[:8] + [[a, b, u + 20000] for a, b, u in probes[8:]]):
            with self.assertRaises(ValueError):
                bounds(invalid)

    def test_reject_wrong_picture_and_invalid_windows(self):
        block = capture()
        for bad in ([[2, 170000]], [[1, 170000], [3, 390000]],
                    [[2, 30000], [3, 390000]], [[2, 170000], [3, 510000]]):
            with self.assertRaises(ValueError):
                compare({'test': [dict(block, arrivals=bad)]})
        second = copy.deepcopy(block)
        with self.assertRaises(ValueError):
            compare({'test': [block, second]})
        del block['taps'][0]['observer']
        with self.assertRaises(ValueError):
            compare({'test': [block]})

    def test_route_counts_and_relative_times(self):
        frames = [dict(arrival_us=a, route=r, published_us=p)
                  for a, r, p in [(100, 1, 0), (150, 2, 130), (180, 2, 155)]]
        self.assertEqual(routes(frames), {1: (100, [0, 1]), 2: (150, [2, 0])})
        for bad in [dict(frames[0], arrival_us=200), dict(frames[0], route=0),
                    dict(frames[1], arrival_us=120)]:
            with self.assertRaises(ValueError):
                routes(frames + [bad])
        self.assertEqual(normalize(['draw', '302', '5', '301'], 300), ['draw', 2, 5, 1])
        self.assertEqual(normalize(['commit', '305', '5', '5'], 300), ['commit', 5, 5, 5])

    def test_offline_join(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            block = capture()
            (folder / 'pg1.clock').write_text(''.join(
                f'{a} {b} {u}\n' for a, b, u in block['clocks']))
            (folder / 'pg1.jsonl').write_text(''.join(
                json.dumps(dict(t, unrelated='private')) + '\n' for t in block['taps']))
            (folder / 'frames.csv').write_text(
                'route,arrival_us,published_us\n2,170000,150000\n3,390000,0\n')
            joined = session(folder, 'pg', 1)
            self.assertNotIn('private', json.dumps(joined))
            self.assertEqual(compare({'pg': joined}), compare({'pg': [block]}))
            (folder / 'frames.csv').write_text('route,arrival_us,published_us\n2,170000,150000\n')
            with self.assertRaises(ValueError):
                session(folder, 'pg', 1)

    def test_physical_runs(self):
        data = json.loads((DOCS / 'control-redmagic.json').read_text())
        rows = compare(data)
        self.assertEqual(set(data), {'pg', 'vod'})
        self.assertEqual(len(rows), 80)
        for game in data.values():
            self.assertEqual([len(b['taps']) for b in game], [20, 20])
        with tempfile.TemporaryDirectory() as temp:
            for name, values in [('events', rows), ('summary', aggregate(rows))]:
                dest = Path(temp) / 'check.csv'
                write(dest, values)
                self.assertEqual(dest.read_bytes(), (DOCS / f'control-redmagic-{name}.csv').read_bytes())
