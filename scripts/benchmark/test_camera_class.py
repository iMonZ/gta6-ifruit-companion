import csv
import gzip
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from camera_ack import observations
from camera_class import compare, validated


class CameraClassTest(unittest.TestCase):
    def setUp(self):
        self.traces = [
            dict(trial=i, policy=policy, dscp=mark, device=phone, seconds=2, motion=1,
                 pts=[0, 500000, 1000000], stop=2000000)
            for i, (policy, mark) in enumerate([("base", 0), ("video", 32),
                                                ("video", 32), ("base", 0)], 1)
            for phone in ("left", "right")
        ]

    def test_requires_both_phones_and_both_conditions(self):
        self.assertEqual(validated(self.traces[::-1]), self.traces)
        for invalid in [[], self.traces[:-1], self.traces[2:6], self.traces + self.traces]:
            with self.assertRaises(ValueError):
                validated(invalid)
        for changes in [dict(dscp=0), dict(stop=1000000), dict(motion=3),
                        dict(policy="base", dscp=0), dict(seconds=0.5)]:
            bad = self.traces.copy()
            bad[2] = dict(bad[2], **changes)
            with self.assertRaises(ValueError):
                validated(bad)

    def test_rejects_an_entire_pair_on_one_policy(self):
        for trace in self.traces[2:4]:
            trace.update(policy="base", dscp=0)
        with self.assertRaises(ValueError):
            validated(self.traces)

    def test_duration_weighted_recording_and_separate_phones(self):
        self.traces[0]["seconds"] = 4

        def observations(ordered):
            for t in ordered:
                yield dict(device=t["device"], policy=t["policy"], frames=3, over250=2,
                           max_ms=500, excess250_ms=500, mbps=3, age_p50_ms=5,
                           age_p95_ms=20, age_over250_pct=0)

        with patch("camera_class.observations", observations):
            left, video, right, _ = compare(self.traces)
        self.assertEqual((left["fps"], left["excess250_pct"]), (1.0, 16.67))
        self.assertEqual((right["fps"], right["excess250_pct"]), (1.5, 25))
        self.assertEqual((video["frames"], video["motion"], video["gaps"]), (6, 2, 4))

    def test_published_traces_reproduce_both_devices(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        with gzip.open(docs / "camera-class.json.gz", "rt") as stream:
            traces = json.load(stream)
        with (docs / "camera-class.csv").open(newline="") as stream:
            published = list(csv.DictReader(stream))
        self.assertEqual(len(published), 16)
        self.assertEqual(len(traces), len(published))
        for actual, row in zip(observations(validated(traces)), published):
            for key in actual.keys() & row.keys():
                self.assertEqual(str(actual[key]), row[key], (row["trial"], row["device"], key))
        results = list(compare(traces))
        self.assertEqual([r["frames"] for r in results], [1401, 1391, 1438, 1341])
        self.assertEqual([r["age_over250_pct"] for r in results], [42.29, 46.58, 43.85, 50.68])
