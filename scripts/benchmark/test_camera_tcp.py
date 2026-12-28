import unittest

from camera_tcp import FIELDS, paired_holds, parse, stalled_spans, window


class CameraTCPTest(unittest.TestCase):
    def test_observe(self):
        sample = """0 8192 192.0.2.1:1234 192.0.2.2:55
    bbr rtt:11.42/3.1 cwnd:22 bytes_sent:600000 bytes_acked:591808 unacked:6
0 0 [::1]:1234 [::2]:61
    cubic rtt:7/2 cwnd:10 bytes_sent:400 bytes_acked:400
0 0 192.0.2.1:1234 192.0.2.3:62
    cubic rtt:9/5 cwnd:16 bytes_sent:910000 bytes_acked:880000
"""
        self.assertEqual(list(parse(sample, 811, {'192.0.2.2': 'phone', '::2': 'tablet'})),
                         [(811, 'phone:55', 8192, 11.42, 600000, 0, 591808, 'bbr', 0, 22, 6)])

    def setUp(self):
        self.rows = [dict(zip(FIELDS, [i * 150000, 'a:55', 2000, i, 200000 * i, 10 * i,
                                       190000 * i, 'cubic', 1000, 34, 8])) for i in range(1, 8)]

    def test_interval(self):
        self.rows[0]['cc'] = self.rows[-1]['cc'] = 'bbr'
        metrics = window(self.rows, 'a', 300000, 1050000, 'cubic')
        self.assertEqual(metrics['tcp_samples'], 5)
        self.assertEqual(metrics['sent_bytes'], 800000)
        self.assertEqual(metrics['retrans_bytes'], 40)
        self.assertEqual(metrics['median_srtt_ms'], 4)
        self.assertEqual(metrics['p95_srtt_ms'], 6)

    def test_ack_holds_are_bounded_by_actual_observations(self):
        for row in self.rows:
            row['acked'] = 1
        self.assertEqual(list(stalled_spans(self.rows)), [(150000, 1050000)])
        self.rows[3]['unacked'] = 0
        self.assertEqual(list(stalled_spans(self.rows)), [(150000, 450000), (750000, 1050000)])
        self.assertEqual(list(stalled_spans(self.rows[:2] + self.rows[-2:])), [])
        self.rows[1]['acked'] = 2
        self.assertEqual(list(stalled_spans(self.rows[:3])), [])

    def test_match_partner_and_desktop(self):
        other = [dict(r, peer='b:66', arrival_us=r['arrival_us']+100) for r in self.rows]
        for row in self.rows[1:4]:
            row['acked'] = self.rows[1]['acked']
        host = [{'arrival_us': t} for t in (299999, 300000, 400000, 600000)]
        args = (host, 'a', 'b', 0, 1200000, 'cubic')
        self.assertEqual(list(paired_holds(self.rows+other, *args)), [
            dict(offset_ms=300, duration_ms=300, desktop_pictures=2, partner_acked_bytes=380000)])
        other[1]['arrival_us'] += 3000
        with self.assertRaises(ValueError):
            list(paired_holds(self.rows+other, *args))

    def test_reject_mixed_or_missing_evidence(self):
        for key, value in [('peer', 'a:56'), ('cc', 'bbr'), ('rtt_ms', 'nan'),
                           ('arrival_us', 150000), ('acked', 0), ('retrans', 0)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                rows = self.rows.copy()
                rows[3] = dict(rows[3], **{key: value})
                window(rows, 'a', 0, 1200000, 'cubic')
        for partial in (self.rows[:2], self.rows[-2:], self.rows[::4], []):
            with self.assertRaises(ValueError):
                window(partial, 'a', 0, 1200000, 'cubic')
