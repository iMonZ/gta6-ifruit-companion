import tempfile
import unittest
from pathlib import Path

from camera_pressure import analyze, frames_for_route, load_samples
from pengvin_pressure import CAMERA_FIELDS, camera_sample


class PressureTest(unittest.TestCase):
    def test_scope_and_system_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            group = Path(tmp)
            for name, value in [('memory.pressure', 2), ('io.pressure', 5), ('system', 91)]:
                (group / name).write_text(f'some avg10=0.00 total=100\nfull total={value}\n')
            (group / 'memory.events.local').write_text('low 8\nhigh 3\nmax 4\noom 5\noom_kill 1\n')
            for field, value in [('current', 512), ('swap.current', 256), ('max', 'max')]:
                (group / ('memory.' + field)).write_text(str(value) + '\n')
            row = dict(zip(('mem', 'io', *CAMERA_FIELDS), camera_sample(group, group / 'system'), strict=True))
            self.assertEqual(row, dict(mem=100, io=100, full=2, iof=5, sys_full=91,
                                       resident=512, swap=256, limit='max', high=3,
                                       max=4, oom=5, killed=1))
            self.assertIsNone(load_samples([dict(row, start=0, end=1)])[0]['limit'])
            (group / 'memory.events.local').unlink()
            with self.assertRaises(FileNotFoundError):
                camera_sample(group, group / 'system')

    def setUp(self):
        self.samples = [
            dict(start=i*20000, end=i*20000+100, resident=500+i, swap=0,
                 limit='800', full=i*100, iof=i*50, sys_full=i*500,
                 high=i//10, max=0, oom=0, killed=0)
            for i in range(32)]
        self.frames = [
            dict(arrival_us=t, route=5, published_us=stamp, timed=1)
            for t, stamp in [(10000, 1000), (50000, 1000), (260000, 251000), (530000, 501001)]]

    def run_analysis(self):
        return analyze(load_samples(self.samples), frames_for_route(self.frames, 5, 10000, 530000))

    def test_threshold_and_duplicates(self):
        r = self.run_analysis()
        self.assertEqual(r['publications'], 3)
        self.assertEqual(r['longest_ms'], 250.001)
        self.assertEqual(r['over_250_ms']['intervals'], 1)
        self.assertEqual(r['other']['intervals'], 1)
        self.assertEqual(r['title_memory_full_ms'], 2.7)
        self.assertEqual(r['system_memory_full_ms'], 13.5)
        self.assertEqual(r['peak_sampled_bytes'], 527)
        self.assertEqual(r['limit_events']['high'], 2)
        self.frames.pop()
        self.assertIsNone(self.run_analysis()['over_250_ms']['median_title_memory_full_pct'])

    def test_reject_lost_coverage(self):
        for bad in [self.samples[1:], self.samples[:-6], self.samples[:5]+self.samples[10:]]:
            with self.assertRaises(ValueError):
                analyze(load_samples(bad), [(10000, 1), (530000, 2)])
        for field, value in [('limit', 'max'), ('full', 0), ('iof', -1), ('start', 0)]:
            original = self.samples[5].copy()
            self.samples[5][field] = value
            with self.assertRaises(ValueError):
                self.run_analysis()
            self.samples[5] = original
        with self.assertRaisesRegex(ValueError, '--camera'):
            load_samples([dict(start=0, end=1, mem=0, io=0)])

    def test_route_change_or_reset(self):
        for field, value in [('timed', 0), ('published_us', 100), ('route', 7), ('arrival_us', 40000)]:
            row = self.frames[2].copy()
            self.frames[2][field] = value
            with self.assertRaises(ValueError):
                self.run_analysis()
            self.frames[2] = row
