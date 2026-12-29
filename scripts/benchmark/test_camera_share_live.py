import csv
import gzip
import json
from pathlib import Path
import unittest

from camera_share_live import compare


DOCS = Path(__file__).resolve().parents[2] / "docs"


class LiveCameraBudget(unittest.TestCase):
    def setUp(self):
        with gzip.open(DOCS / "camera-share-live.json.gz", "rt") as source:
            self.windows = json.load(source)

    def test_reject_incomplete_and_mislabeled_trials(self):
        with self.assertRaises(ValueError):
            list(compare(self.windows[:-1]))
        w = self.windows[1]
        for change in (dict(trial=1), dict(game="Vodka"), dict(mode="default"),
                       dict(driver="REDMAGIC"), dict(order="B"), dict(sharing=[0, 1]),
                       dict(phones=w["phones"][:1]), dict(source=w["source"][1:])):
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                list(compare([self.windows[0], dict(w, **change)] + self.windows[2:]))

    def test_require_complete_uncontested_input(self):
        driver, observer = self.windows[0]["phones"]
        for phone, key in ((driver, "samples"), (observer, "commands"), (driver, "overflow")):
            phone[key] += 1
            with self.assertRaises(ValueError):
                list(compare(self.windows))
            phone[key] -= 1

    def test_presentation_error_does_not_change_queue_timing(self):
        p = self.windows[0]["phones"][0]
        p["queue"][0][2] = p["pts"][1] + 100
        accepted = next(compare(self.windows))
        p["queue"][0][2] += 1
        flagged = next(compare(self.windows))
        self.assertEqual(flagged["pts_outliers"], accepted["pts_outliers"] + 1)
        self.assertEqual(accepted["queue_extra_p95_ms"], flagged["queue_extra_p95_ms"])
        self.assertEqual(accepted["excess_ms"], flagged["excess_ms"])

    def test_saved_results(self):
        rows = list(compare(self.windows))
        self.assertEqual(len(rows), 16)
        with (DOCS / "camera-share-live.csv").open(newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream)), [{k: str(v) for k, v in row.items()} for row in rows])
