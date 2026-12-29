import gzip
import json
from pathlib import Path
import unittest

import recording_exit

from record_timeline import pressure_windows, read_samples, summarize, verify


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.counts = dict(received=3, timed=2, beforeStart=1, overflow=0, sampled=2)
        self.lines = ["samples 9 0 1 0 -1", "samples 7 0 10 110 -1 20 111 10000",
                      "samples 7 2 30 300112 30000"]

    def test_read_stall_does_not_imply_playback_stall(self):
        rows = read_samples(self.lines, 7, self.counts)
        out = summarize(rows, [0, 10000, 30000], [10, 20, 30], [(30, "selected")])
        self.assertEqual(out["read_gaps"], 1)
        self.assertEqual(out["relay_matches"], 1)
        self.assertEqual(out["pauses"], [])

    def test_stop_checks_cutoff_and_real_packet_times(self):
        from record_timeline import manual_stop
        rows = [(8_000_000, 30_000, 30_000), (9_000_000, 1_040_000, 1_030_000),
                (9_200_000, 1_700_000, -1), (9_800_000, 2_050_000, 1_830_000)]
        times = [0, 30_000, 1_030_000, 1_830_000]
        counts = dict(received=4, timed=4, beforeStart=0, overflow=0, sampled=3, encoded=4,
                      wallUs=2_000_000, spanUs=1_830_000, stopSpanUs=1_030_000, tailFrames=1)
        result = manual_stop(rows, times, counts, [8_000_000, 9_800_000])
        self.assertEqual(result, dict(gained_us=800_000, late_us=50_000, matched=1))
        self.assertEqual(manual_stop(rows, times, dict(counts, wallUs=2_100_000,
                         stopSpanUs=1_830_000, tailFrames=0), [])['gained_us'], 0)
        for changed in [dict(stopSpanUs=-1), dict(stopSpanUs=30_000), dict(tailFrames=0),
                        dict(spanUs=1_840_000), dict(overflow=1), dict(wallUs=1_830_000)]:
            with self.assertRaises(ValueError):
                manual_stop(rows, times, counts | changed, [])
        for last in [(9_950_000, 2_050_000, 1_830_000), (9_800_000, 3_000_000, 1_830_000)]:
            with self.assertRaises(ValueError):
                manual_stop(rows[:-1] + [last], times, counts, [])
        with self.assertRaises(ValueError):
            manual_stop(rows, [0, 30_000, 1_300_000, 1_830_000], counts, [])

    def test_missing_batch_repeated_route_overflow_and_wrong_clock(self):
        for lines in [self.lines[:2], self.lines * 2, self.lines + ["samples 7 3 40 123"],
                      [*self.lines[:2], "samples 7 2 30 99 30000"]]:
            with self.assertRaises(ValueError):
                read_samples(lines, 7, self.counts)
        for change in [dict(overflow=1), dict(timed=1), dict(sampled=3)]:
            with self.assertRaises(ValueError):
                read_samples(self.lines, 7, self.counts | change)

    def test_source_and_sampling_coverage(self):
        rows = [(10, 10, 250000), (60, 60, -1), (90, 90, 500001)]
        decisions = [(20, "replaced"), (30, "paced"), (40, "stale"), (60, "selected")]
        stats = summarize(rows, [0, 250000, 500001], [10, 20, 30, 40, 50, 60, 90], decisions)
        gap, = stats["pauses"]
        self.assertEqual(gap["between"], dict(unsampled=1, untraced=1, replaced=1, paced=1, stale=1))
        self.assertEqual(gap["largest_observed_step_us"], 30)
        self.assertEqual(gap["source_span_us"], 80)

    def test_opening_has_no_measured_source_stamp(self):
        out = summarize([(10, 40, 250001)], [0, 250001], [], [])
        self.assertTrue(out["pauses"][0]["opening"])

    def test_ambiguous_or_misaligned_evidence_rejected(self):
        rows = read_samples(self.lines, 7, self.counts)
        for stamps in [[0, 30000], [0, 10000, 35000], [0, 30000, 10000]]:
            with self.assertRaises(ValueError):
                summarize(rows, stamps, [], [])
        for events in [[(20, "paced")], [(20, "selected")] * 2, [(15, "unknown")]]:
            with self.assertRaises(ValueError):
                summarize(rows, [0, 10000, 30000], [], events)

    def test_missing_record_tap_requires_explicit_queue_measurement(self):
        path = Path(__file__).resolve().parents[2] / "docs/camera-double-record.json"
        run = json.loads(path.read_text())[0]
        control = recording_exit.summarize(run)
        run["events"] = run["events"][2:]
        run["counters"] = {"wallUs": control["tap_ms"] * 1000}
        with self.assertRaises(ValueError):
            recording_exit.summarize(run)
        result = recording_exit.audit(run, missing_start=True)
        self.assertIsNone(result["tap_ms"])
        self.assertEqual(result["commit_ms"], control["commit_ms"])
        run["counters"]["wallUs"] = 1
        with self.assertRaises(ValueError):
            recording_exit.audit(run, missing_start=True)

    def test_long_recordings(self):
        path = Path(__file__).resolve().parents[2] / "docs/camera-timeline.json.gz"
        trials = json.loads(gzip.decompress(path.read_bytes()))
        expected = {(runner, phone, seconds) for runner in ["PengVIn", "Vodka"]
                    for phone in ["Fold7", "REDMAGIC"] for seconds in (60, 36)}
        self.assertEqual(len(trials), 10)
        qualified = set()
        for trial in trials:
            self.assertGreater(trial["media"]["seconds"], trial["replay_seconds"])
            stats = verify(trial)
            if stats["motion_qualified"]:
                qualified.add((trial["runner"], trial["handset"], trial["replay_seconds"]))
            else:
                with self.assertRaises(ValueError):
                    recording_exit.summarize(trial)
            self.assertEqual(stats["received"], stats["observed_matches"])
            self.assertGreater(stats["relay_matches"], 0)
            self.assertEqual(len(stats["pauses"]), trial["media"]["over250"])
        self.assertEqual(qualified, expected)

    def test_pressure_uses_bracketing_samples_and_skips_partial_windows(self):
        rows = [(1, 0, 1000), (700000, 800000, 701000)]
        stamps = [1, 251000, 401000, 700000]
        arrivals = [0, 270000, 410000, 710000]
        samples = [(0, 0), (200000, 100000), (300000, 120000), (500000, 130000)]
        result = pressure_windows(rows, stamps, arrivals, samples)
        self.assertEqual(result["long"], dict(intervals=1, median_full_percent=40.0))
        self.assertEqual(result["other"], dict(intervals=1, median_full_percent=10.0))
        with self.assertRaises(ValueError):
            pressure_windows(rows, stamps, arrivals, samples[::-1])

    def test_rebuilt_relay_kept_both_vodka_traces(self):
        path = Path(__file__).resolve().parents[2] / "docs/camera-timeline-followup.json.gz"
        trials = json.loads(gzip.decompress(path.read_bytes()))
        self.assertEqual(sorted(t["handset"] for t in trials), ["Fold7", "REDMAGIC"])
        for trial in trials:
            self.assertEqual(trial["runner"], "Vodka")
            self.assertEqual(trial["subscription"]["evicted"], 0)
            self.assertGreater(len(trial["decisions"]), 2048)
            self.assertLessEqual(len(trial["decisions"]), 4800)
            stats = verify(trial)
            self.assertTrue(stats["motion_qualified"])
            self.assertIsNotNone(stats["record_to_exit_ms"])
            self.assertEqual(stats["received"], stats["relay_matches"])
            for gap in stats["pauses"]:
                self.assertNotIn("untraced", gap["between"])
