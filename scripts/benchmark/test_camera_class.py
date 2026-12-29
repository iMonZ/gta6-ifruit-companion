import csv
import gzip
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from camera_ack import observations
from camera_class import compare, queue_stats, validated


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

    def test_guard_needs_independent_windows_and_balanced_order(self):
        for t in self.traces:
            enabled = bool(t.pop("dscp")) != (t["device"] == "left")
            t.update(policy="guard" if enabled else "base", guard=enabled,
                     stop=t["stop"] + t["trial"], input=100, paced=10, selected=85)
        self.assertEqual(validated(self.traces[::-1], experiment="guard"), self.traces)
        for bad in [self.traces[2:], self.traces[:4], self.traces + self.traces]:
            with self.assertRaises(ValueError):
                validated(bad, experiment="guard")
        for changes in [dict(guard=False), dict(policy="base", guard=False),
                        dict(paced=101), dict(selected=0), dict(motion=0)]:
            with self.assertRaises(ValueError):
                validated([dict(self.traces[0], **changes)] + self.traces[1:], experiment="guard")

    def test_pacing_readback_and_queue_window(self):
        for r in self.traces:
            if r.pop("dscp"):
                r.update(policy="pace", rate_limit=768000, unsent_limit=4096)
            else:
                r.update(rate_limit=-1, unsent_limit=0)
        self.assertEqual(validated(self.traces, experiment="pacing"), self.traces)
        with self.assertRaises(ValueError):
            validated(self.traces)
        for field in ("rate_limit", "unsent_limit"):
            bad = self.traces.copy()
            bad[2] = dict(bad[2], **{field: 123})
            with self.assertRaises(ValueError):
                validated(bad, experiment="pacing")
        trace = dict(stop=200, sockets=[
            dict(arrival_us=t, notsent=n, pacing_bps=p)
            for t, n, p in [(-1, 50000, 9000000), (0, 4999, 6144000),
                            (150, 4000, 123456), (200, 6000, 8888888)]])
        self.assertEqual(queue_stats(trace), dict(unsent_p95=4999, pacing_peak=6144000))
        trace["sockets"][2]["pacing_bps"] = 0
        with self.assertRaises(ValueError):
            queue_stats(trace)

    def test_lock_request_needs_acquisition_and_release(self):
        for r in self.traces:
            r.update(held=bool(r.pop("dscp")), released=True)
            r["policy"] = "lock" if r["held"] else "base"
        self.assertEqual(validated(self.traces, experiment="radio"), self.traces)
        for i, field in [(1, "held"), (2, "held"), (3, "released")]:
            bad = self.traces.copy()
            bad[i] = dict(bad[i], **{field: not bad[i][field]})
            with self.assertRaises(ValueError):
                validated(bad, experiment="radio")

    def test_packed_camera_trials(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        with gzip.open(docs / "camera-pack.json.gz", "rt") as stream:
            traces = json.load(stream)
        with (docs / "camera-pack.csv").open() as data:
            expected = list(csv.DictReader(data))
        result = [{k: str(v) for k, v in r.items()} for r in compare(traces, experiment="pack")]
        self.assertEqual(result, expected)
        enabled = next(t for t in traces if t["policy"] == "zeros")
        for change in [dict(packed=0), dict(packed=enabled["selected"] + 1),
                       dict(saved=0), dict(policy="base"), dict(policy="future"),
                       dict(policy="base", saved=0, packed=0)]:
            bad = [dict(t, **change) if t is enabled else t for t in traces]
            with self.assertRaises(ValueError):
                validated(bad, experiment="pack")

    def test_published_guard_trials(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        with gzip.open(docs / "camera-guard.json.gz", "rt") as stream:
            traces = json.load(stream)
        with (docs / "camera-guard.csv").open() as data:
            expected = list(csv.DictReader(data))
        result = [{k: str(v) for k, v in r.items()} for r in compare(traces, experiment="guard")]
        self.assertEqual(result, expected)

    def test_published_pacing_trials(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        with gzip.open(docs / "camera-kernel.json.gz", "rt") as stream:
            traces = json.load(stream)
        rows = list(compare(traces, experiment="pacing"))
        self.assertEqual([r["frames"] for r in rows], [1372, 929, 1420, 941])
        self.assertEqual([r["peak_pacing_bps"] for r in rows if r["policy"] == "pace"],
                         [6144000, 6144000])

    def test_published_wifi_lock_trials(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        with gzip.open(docs / "camera-radio.json.gz", "rt") as stream:
            traces = json.load(stream)
        rows = list(compare(traces, experiment="radio"))
        self.assertEqual([r["frames"] for r in rows], [1394, 1286, 1414, 1370])
        self.assertEqual([r["gaps"] for r in rows], [40, 56, 38, 39])
