import csv
import gzip
import json
from pathlib import Path
import unittest

from camera_decisions import analyze, attribute, match_reports


DOCS = Path(__file__).resolve().parents[2] / "docs"


def report(*stamps):
    return dict(events=[[t, "selected"] for t in stamps], shared_inputs=2,
                writes_at_least_80ms=1, max_write_us=80_000, socket_bytes=1024)


class CameraDecisions(unittest.TestCase):
    def test_match_whole_queues_independent_of_order(self):
        phones = [dict(queue=[[1, 0, 1], [3, 1, 2]]), dict(queue=[[2, 0, 1]])]
        a, b = report(1, 3), report(1, 2)
        self.assertEqual(match_reports(phones, [b, a]), [a, b])
        for reports in ([a], [a, report(2, 2)], [report(1), b], [a, dict(b, shared_inputs=0)],
                        [report(1, 2, 3), report(1, 2, 3)], [a, dict(b, events=[[2, "paced"]])]):
            with self.subTest(reports=reports), self.assertRaises(ValueError):
                match_reports(phones, reports)

    def test_observation_is_distinct_from_selection(self):
        # The preview and a gap with an out-of-tolerance endpoint are excluded.
        phone = dict(queue=[[1, 0, 300000], [7, 1, 600100], [9, 2, 900101]],
                     pts=[0, 300000, 600000, 900000])
        trace = report(1, 4, 7, 9)
        trace["events"].extend([[2, "paced"], [3, "replaced"], [5, "stale"]])
        result = attribute(phone, trace, list(range(1, 10)))
        self.assertEqual(result["timed_gaps"], 1)
        self.assertEqual(result["intermediate"], 5)
        self.assertEqual(result["gaps_with_selected"], 1)
        for key in ("paced", "replaced", "stale", "selected", "unobserved"):
            self.assertEqual(result[key], 1)

    def test_rebuild_table(self):
        with gzip.open(DOCS / "camera-decisions.json.gz", "rt") as stream:
            rows = list(analyze(json.load(stream)))
        self.assertEqual(len(rows), 8)
        for row in rows:
            self.assertEqual(row["intermediate"], sum(row[k] for k in
                             ("paced", "replaced", "stale", "selected", "unobserved")))
        with (DOCS / "camera-decisions.csv").open(newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream)), [{k: str(v) for k, v in r.items()} for r in rows])
