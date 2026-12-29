import csv
import gzip
import json
from pathlib import Path
import unittest

from camera_embedded import analyze, gap_evidence


DOCS = Path(__file__).resolve().parents[2] / "docs"


class EmbeddedCamera(unittest.TestCase):
    def setUp(self):
        with gzip.open(DOCS / "camera-embedded.json.gz", "rt") as stream:
            self.windows = json.load(stream)

    def test_preserve_unobserved_counters_and_driver_order(self):
        for change in (dict(mode="shared"), dict(sharing=[]), dict(paced=[0, 0]),
                       dict(order="B"), dict(driver="REDMAGIC"), dict(game="Vodka")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                list(analyze([dict(self.windows[0], **change), *self.windows[1:]]))
        with self.assertRaises(ValueError):
            list(analyze(self.windows[:-1]))

    def test_reject_timing_error_before_attributing_gaps(self):
        observer = self.windows[0]["phones"][1]
        observer["queue"][0][2] = observer["pts"][1] + 101
        with self.assertRaisesRegex(ValueError, "align MP4"):
            list(analyze(self.windows))

    def test_exclude_preview_endpoints_and_partial_overlap(self):
        # Exclude preview, uncovered first and last source intervals and
        # exactly 250 ms. The peer records only the endpoints of 3..5.
        phone = dict(pts=[0, 300000, 600000, 900000, 1150000, 1450000],
                     queue=[[1], [3], [5], [7], [9]])
        peer = dict(queue=[[2], [3], [5], [6], [8]])
        positions = {n: n - 1 for n in range(1, 10)}
        self.assertEqual(gap_evidence(phone, peer, positions),
                         dict(covered_gaps=1, min_intermediate=1, max_intermediate=1,
                              gaps_with_peer_picture=0))
        peer["queue"].insert(2, [4])
        self.assertEqual(gap_evidence(phone, peer, positions)["gaps_with_peer_picture"], 1)

    def test_recompute_every_row(self):
        rows = list(analyze(self.windows))
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r["shared_inputs"] == "" for r in rows))
        self.assertTrue(all(r["gaps"] == r["covered_gaps"] for r in rows))
        with (DOCS / "camera-embedded.csv").open(newline="") as stream:
            expected = list(csv.DictReader(stream))
        self.assertEqual(expected, [{k: str(v) for k, v in row.items()} for row in rows])
