import copy
import csv
import gzip
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

import build_camera_socket
from camera_socket import bounds, events, interior, largest_hole, summarize, unpack
from capture_camera_socket import sample

DOCS = Path(__file__).resolve().parents[2] / 'docs'


class SocketTest(unittest.TestCase):
    def test_preview_isolated(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / 'preview'
            build_camera_socket.prepare(dest)
            build = (dest / 'build.sh').read_text()
            self.assertIn('--rename-manifest-package com.gta6.ifruit.preview', build)
            self.assertNotIn('KEYSTORE:-', build)
            source = (dest / 'src/com/gta6/ifruit/MjpegStream.java').read_text()
            self.assertIn('if (!endpoint.pinned()) throw', source)
            self.assertIn('reader.trace = trace;', source)

    def test_private_snapshot(self):
        blob = b''.join(struct.pack('>5q', k, 101, 105, 2, 1100) for k in range(3))
        self.assertEqual(unpack(blob + b'partial', 100, 1000),
                         [[[1, 5, 1100]], [[1, 5, 2, 1100]], [[1, 5, 100]]])
        with self.assertRaises(ValueError):
            unpack(struct.pack('>5q', 3, 0, 0, 0, 0), 0, 0)

    def test_only_one_peer(self):
        text = ('ESTAB 0 2080 192.0.2.1:100 192.0.2.2:999\n'
                '  bbr bytes_sent:2000000 bytes_acked:1997920 cwnd:32 mss:1448 snd_wnd:131072 unacked:2\n')
        self.assertEqual(list(sample(text, '192.0.2.2', 200, 210)),
                         [['camera:999', 200, 210, 2080, 0, '1997920', 0,
                           '32', '1448', '131072', '2', 0, 0]])
        self.assertFalse(list(sample(text, '192.0.2.3', 200, 210)))

    def test_uncertain_edges(self):
        rows = [[1, 10], [12, 15], [16, 19], [20, 25]]
        self.assertEqual(interior(rows, 8, 23), rows[1:3])
        self.assertEqual(largest_hole(rows[1:3], 8, 23), 7)
        self.assertEqual(largest_hole([], 8, 23), 15)

    def test_archived_sessions(self):
        with gzip.open(DOCS / 'camera-socket.json.gz') as f:
            sessions = json.load(f)
        self.assertEqual({(s['phone'], s['run']) for s in sessions},
                         {(name, i) for name in ('REDMAGIC', 'Fold7') for i in range(1, 5)})
        rows = [r for s in sessions for r in events(s)]
        for margin, expected in [(0, (137, 136, 134)), (20000, (136, 126, 124))]:
            totals = summarize([r for s in sessions for r in events(s, margin)])
            self.assertEqual(tuple(totals[k] for k in ("pauses", "measured", "ack_progress")), expected)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        self.assertEqual(buf.getvalue(), (DOCS / 'camera-socket.csv').read_text())
        data = copy.deepcopy(sessions[0])
        data['tcp'] = data['tcp'][:1]
        self.assertTrue(all(r['acked'] is None for r in events(data)))
        data['queue'] = [[a, b, 0] for a, b, _ in data['queue']]
        with self.assertRaisesRegex(ValueError, 'positive control'):
            list(events(data))
        data['clocks'][-1][2] += 250000
        with self.assertRaisesRegex(ValueError, 'Inconsistent clocks'):
            bounds(data['clocks'], data['stop'])


if __name__ == '__main__':
    unittest.main()
