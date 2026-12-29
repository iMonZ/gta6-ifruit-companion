import csv
import gzip
import json
from pathlib import Path
import unittest

from camera_overlap import overlap, pairs


class ConcurrentPreviews(unittest.TestCase):
    def test_age_threshold_and_shared_hold(self):
        stream = [250000, 250001] * 5
        match = overlap(stream, stream)
        self.assertEqual((match["both_old"], match["independent"], match["difference_pp"]), (50, 25, 25))
        self.assertEqual((match["shifted_min"], match["shifted_max"]), (0, 50))
        opposite = overlap(stream, stream[::-1])
        self.assertEqual(opposite["difference_pp"], -25)

    def test_always_old_is_not_evidence_of_shared_timing(self):
        result = overlap([300000] * 20, [0] * 5 + [300000] * 15)
        self.assertEqual((result["both_old"], result["independent"]), (75, 75))
        with self.assertRaises(ValueError):
            overlap([0] * 15, [0] * 16)

    def test_all_published_windows(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        actual = []
        for dataset, mode in [("class", "class"), ("kernel", "pacing"), ("radio", "radio")]:
            with gzip.open(docs / f"camera-{dataset}.json.gz", "rt") as stream:
                for row in pairs(json.load(stream), mode):
                    actual.append({key: str(value) for key, value in row.items()})
        self.assertEqual(len(actual), 24)
        with (docs / "camera-overlap.csv").open(newline="") as stream:
            self.assertEqual(actual, list(csv.DictReader(stream)))
