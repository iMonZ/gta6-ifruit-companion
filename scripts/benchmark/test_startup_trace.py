import struct
import tempfile
import unittest
from pathlib import Path

from startup import summarize
from startup_trace import read_trial


class TraceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        stamp = 2**32 - 5
        # Simulate a wrap, one final encode interrupted by Stop, and extra
        # traffic after 17 seconds. Only the covered window should be exported.
        inputs = [(9, 0, 0), (8, stamp - 40, 0), (10, 70, 0), (11, 1, 0),
                  (7, stamp, 0), (1, 1, 4321), (7, 995, 0), (1, 2, 8765),
                  (7, 18000, 0), (1, 3, 4890), (7, 18040, 0)]
        (self.path / 'timeline').write_bytes(b''.join(
            struct.pack('>qqqq', i, *event) for i, event in enumerate(inputs)))
        events = [(0, 8, 2097152, 204), (100, 5, 1, 4321), (101, 6, 1, 204),
                  (1050, 5, 2, 8765), (1052, 6, 2, 204), (18080, 5, 3, 4890)]
        (self.path / 'relay').write_text(''.join(
            f'trace {(5000 + t) * 1000000} {k} {n} {v}\n' for t, k, n, v in events))
        (self.path / 'time').write_text(
            'epoch 4000000000 0\n' + f'clock 500 520 {stamp - 550}\n' * 3
            + 'frame 0 900 920\nframe 1 1110 1130\nframe 2 2080 2100\nframe 3 18001 18021\n'
            + f'clock 20000 20020 {stamp + 18950}\n' * 3 + 'epoch 24000000000 20000000000\n')
        (self.path / 'symbols').write_text('123456789 25\n-1 0\n995 60\n18000 50\n')
        (self.path / 'corrected').write_text(f'123456789 25\n{stamp} 50\n')

    def test_relative_times_and_redaction(self):
        data = read_trial(self.path)
        self.assertEqual(data['jpeg'], [(-40, 0)])
        self.assertEqual(data['avc'], [(1, 0, 4321), (2, 1000, 8765)])
        self.assertEqual([row[2] for row in data['observations']], [None, 0, 1000, None])
        self.assertEqual(summarize(**data)['age_median_ms'], 30)

    def test_reject_interrupted_capture(self):
        p = self.path / 'time'
        p.write_text(p.read_text().replace('frame 3 18001 18021\n', ''))
        with self.assertRaisesRegex(ValueError, 'capture'):
            read_trial(self.path)

    def test_reject_unfiltered_logs(self):
        with (self.path / 'relay').open('a') as f:
            f.write('other unrelated log data\n')
        with self.assertRaisesRegex(ValueError, 'filtered'):
            read_trial(self.path)
