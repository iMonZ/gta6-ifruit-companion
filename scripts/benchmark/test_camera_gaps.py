import unittest

from camera_gaps import gaps


class RecordingGaps(unittest.TestCase):
    def test_distinguish_missing_pictures_and_admission(self):
        host = [1, 100, 200, 300, 400, 500, 600, 700, 800]
        reads = [(100, 10, 300_000), (300, 20, 600_000), (400, 20, 610_000),
                 (500, 30, 900_000), (600, 40, 1_200_000), (700, 50, 1_450_000)]
        queue = [0, 300_000, 600_000, 900_000, 1_200_000, 1_450_000]
        events = gaps(host, reads, queue, queue)
        self.assertEqual([e['kind'] for e in events], ['opening', 'host_only', 'reader', 'neither'])
        self.assertEqual(events[1]['host_only'], 1)
        self.assertEqual(events[2]['phone_between'], 1)
        self.assertEqual(events[3]['host_between'], 0)

    def test_uses_actual_packet_threshold(self):
        reads = [(10, 1, 100_000), (30, 2, 350_000)]
        queue = [0, 100_000, 350_000]
        event, = gaps([10, 20, 30], reads, queue, [0, 99_999, 350_000])
        self.assertEqual(event['gap_us'], 250_001)
        self.assertEqual(event['arrival_us'], 1)

    def test_reject_incomplete_or_ambiguous_evidence(self):
        reads = [(10, 1, 100_000), (30, 2, 400_000)]
        queue = [0, 100_000, 400_000]
        for host, frames, saved in (
            ([10, 20], reads, queue),
            ([10, 30, 20], reads, queue),
            ([10, 30], reads, queue[:-1]),
            ([10, 30], reads, [0, 100_000, 401_001]),
            ([10, 30], reads + [(31, 3, 400_000)], queue),
            ([10, 30], reads[::-1], queue),
        ):
            with self.assertRaises(ValueError):
                gaps(host, frames, queue, saved)


class ArchivedCameraTraces(unittest.TestCase):
    def test_live_reports_match_observations(self):
        self.check_reports('camera-live-28', 'camera-live-28-intervals.csv', 6)

    def test_optimized_jpeg_reports_match_observations(self):
        self.check_reports('camera-jpeg-live', 'camera-jpeg-intervals.csv', 4)

    def check_reports(self, stem, events_file, trials):
        import csv
        import gzip
        import json
        from pathlib import Path

        from camera_age import measure

        docs = Path(__file__).resolve().parents[2] / 'docs'
        with gzip.open(docs / f'{stem}.json.gz', 'rt') as source:
            traces = json.load(source)
        with (docs / f'{stem}.csv').open(newline='') as source:
            summary = list(csv.DictReader(source))
        with (docs / events_file).open(newline='') as source:
            intervals = list(csv.DictReader(source))

        self.assertEqual(len(traces), 4 * trials)
        expected = {(game, trial, phone) for game in ('pg', 'vod')
                    for trial in range(1, trials + 1) for phone in ('Fold7', 'REDMAGIC')}
        for trace, row in zip(traces, summary, strict=True):
            label = {k: str(trace[k]) for k in ('game', 'trial', 'phone', 'quality')}
            with self.subTest(**label):
                expected.remove((trace['game'], trace['trial'], trace['phone']))
                for key, value in label.items():
                    self.assertEqual(value, row[key])
                self.assertEqual(row['overflow'], '0')
                self.assertEqual(len(trace['reads']), int(row['received']))
                self.assertEqual(len(trace['saved']), int(row['frames']))
                host = set(trace['host'])
                matched = sum(source in host for source, _, _ in trace['reads'])
                self.assertEqual(matched, int(row['matched']))
                events = gaps(trace['host'], trace['reads'], trace['admitted'], trace['saved'])
                self.assertEqual(len(events), int(row['over250']))
                for event in events:
                    recorded = intervals.pop(0)
                    actual = dict(label, **{k: str(v) for k, v in event.items()})
                    self.assertEqual(actual, {k: v for k, v in recorded.items() if v})
                age = measure(trace['handoffs'], trace['clocks'], 0, trace['stop'])
                for key, value in age.items():
                    self.assertEqual(str(value), row[key])
        self.assertFalse(expected)
        self.assertFalse(intervals)
