import csv
import gzip
import json
from pathlib import Path
import unittest

from camera_path import coincident, compare, control, summary


DOCS = Path(__file__).resolve().parents[2] / "docs"


class CameraPath(unittest.TestCase):
    def setUp(self):
        self.window = dict(stop=400_000, offset_change=-2,
                           local=[(-5, -2), (20_000, 20_100), (399_999, 400_010)],
                           gateway=[(1, 99_999, 100_000), (2, 300_000, 100_001),
                                    (3, 400_000, 2000)])

    def test_delayed_first_reply_and_exclusive_end(self):
        stats, replies = control(self.window)
        self.assertEqual(replies, [(99_999, 100_000), (300_000, 100_001)])
        self.assertEqual(stats["slow"], 1)
        self.assertEqual(stats["local_gap_ms"], 379.91)
        ages = [0] * 40
        ages[9], ages[10], ages[30] = 250_001, 0, 250_000
        self.assertEqual(coincident(ages, replies), dict(old_prompt=1, old_slow=0,
                                                       prompt_samples=1, slow_samples=1))

    def test_shift_never_wraps_at_the_edges(self):
        visits = [(0, 100), (90_000, 100_001)]
        ages = [300_000] * 10
        self.assertEqual(coincident(ages, visits, -1)["prompt_samples"], 0)
        self.assertEqual(coincident(ages, visits, 1)["slow_samples"], 0)

    def test_no_latency_imputed_for_missing_reply(self):
        stats, replies = control(dict(self.window, gateway=self.window["gateway"][::2]))
        self.assertEqual(stats["missing"], 1)
        self.assertEqual(replies, [(99_999, 100_000)])

    def test_reordered_replies_keep_receive_time(self):
        probes = [(1, 40_000, 120_000), (3, 350_000, 5000), (2, 351_000, 215_000),
                  (4, 560_000, 2000)]
        stats, replies = control(dict(self.window, gateway=probes))
        self.assertEqual(stats["slow"], 2)
        self.assertEqual(replies[-1], (351_000, 215_000))
        probes[2] = probes[1]
        with self.assertRaises(ValueError):
            control(dict(self.window, gateway=probes))

    def test_reject_missing_or_unsynchronized_controls(self):
        probes = self.window["gateway"]
        for changes in (dict(local=[]), dict(local=[(0, -1), (399_000, 401_000)]),
                        dict(gateway=probes[1:]),
                        dict(gateway=probes[:2]), dict(offset_change=-1001)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                control(dict(self.window, **changes))

    def test_incomplete_or_mislabeled_series(self):
        with gzip.open(DOCS / "camera-path.json.gz", "rt") as stream:
            windows = json.load(stream)
        for changes in (dict(mode="default"), dict(paced=[1]), dict(phones=[]),
                        dict(phones=windows[0]["phones"] * 2)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                list(compare([dict(windows[0], **changes)] + windows[1:]))
        with self.assertRaises(ValueError):
            list(compare(windows[:-1]))
        windows[1]["phones"][1]["stop"] -= 1
        with self.assertRaises(ValueError):
            list(compare(windows))

    def test_published_comparison(self):
        with gzip.open(DOCS / "camera-path.json.gz", "rt") as stream:
            rows = list(compare(json.load(stream)))
        with (DOCS / "camera-path.csv").open(newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(list(reader), [{k: str(r.get(k, "")) for k in reader.fieldnames}
                                            for r in rows])
        self.assertEqual(len(rows), 27)
        self.assertEqual(sum(r["mode"] == "desktop" for r in rows), 3)
        self.assertTrue(all(r["paced"] for r in rows if r["mode"] == "default"))
        groups = list(summary(rows))
        self.assertEqual(len(groups), 9)
        self.assertTrue(all(group["trials"] == 3 for group in groups))
        for group in groups:
            matches = [r for r in rows if r["mode"] == group["mode"]
                       and r["condition"] == group["condition"]
                       and r.get("device") == group.get("device")]
            self.assertEqual(sum(r["replies"] for r in matches), group["replies"])
            self.assertEqual(sum(r["slow"] for r in matches), group["slow"])

    def test_published_chart(self):
        from camera_path_plot import plot
        from xml.etree import ElementTree
        with gzip.open(DOCS / "camera-path.json.gz", "rt") as stream:
            window = next(w for w in json.load(stream) if w["mode"] == "default" and len(w["phones"]) == 2)
        chart = plot(window)
        self.assertEqual(chart, (DOCS / "camera-path.svg").read_text().strip())
        root = ElementTree.fromstring(chart)
        self.assertEqual(len(root.findall(".//{*}polyline")), 3)
        self.assertEqual(len(root.findall(".//{*}circle")), control(window)[0]["replies"])


class SharedViewerBudget(unittest.TestCase):
    def setUp(self):
        with gzip.open(DOCS / "camera-share.json.gz", "rt") as stream:
            self.windows = json.load(stream)

    def test_reject_unconfirmed_or_mismatched_windows(self):
        windows = self.windows
        for changes in (dict(sharing=[]), dict(sharing=[1]), dict(sharing=[1, 0]),
                        dict(paced=[0, 10]), dict(mode="default"), dict(phones=[])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                list(compare([windows[0], dict(windows[1], **changes)] + windows[2:], sharing=True))
        with self.assertRaises(ValueError):
            list(compare(windows, sharing=False))
        windows[0]["phones"][0]["mode"] = "shared"
        with self.assertRaises(ValueError):
            list(compare(windows, sharing=True))

    def test_paired_budget_results(self):
        rows = list(compare(self.windows, sharing=True))
        self.assertEqual(len(rows), 16)
        with (DOCS / "camera-share.csv").open(newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream)), [{k: str(v) for k, v in row.items()} for row in rows])
        groups = list(summary(rows))
        self.assertEqual(len(groups), 4)
        for group in groups:
            matching = [r for r in rows if r["mode"] == group["mode"] and r["device"] == group["device"]]
            self.assertEqual(group["trials"], 4)
            self.assertEqual(group["motion"], sum(r["motion"] for r in matching))
            self.assertEqual(group["replies"], sum(r["replies"] for r in matching))
            self.assertEqual(group["excess_pct"], round(sum(r["excess250_ms"] for r in matching)
                                                        / sum(r["seconds"] for r in matching) / 10, 2))
