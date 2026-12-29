import gzip
import json
from pathlib import Path
import tempfile
import unittest

from build_vodka_control import prepare
import control_response
from vodka_control import analyze


class VodkaControlTests(unittest.TestCase):
    def setUp(self):
        self.commands = []
        self.events = []
        for i in range(2):
            at = i * 1000
            route = i + 2
            self.commands.append(dict(action="exit" if i else "open", timed=not i, start=at,
                                      before=route-1, after=route, jpeg=at+500))
            self.events.extend([[at+t, k, v, d, 0] for t, k, v, d in [
                (1, 1+i, route-1, 0), (2, 4, 27 if i else 13, 1), (100, 5, 1-i, i),
                (135, 6, route, 1-i), (140, 7, route, 100), (160, 8, route, 100),
                (175, 7, route, 101), (200, 8, route, 101), (250, 9, route, 101),
                (252, 10, route, 0), (260, 11, route, 0), (265, 12, route, 0)]])

    def test_matches_the_copy_that_was_read_back(self):
        rows = analyze(self.commands, self.events)
        self.assertEqual(rows[0]["to_copy_us"], 40)
        self.assertEqual(rows[1]["submit_us"], 25)
        self.assertEqual(rows[0]["confirm_us"], 35)
        self.assertEqual(rows[1]["total_us"], 264)

    def test_incomplete_conflicting_or_dropped(self):
        for events in (self.events[1:], self.events + [self.events[0]],
                       self.events + [[10, 5, 0, 1, 1]], self.events + [[250, 6, 4, 0, 0]],
                       self.events + [[250, 10, 2, 0, 0]], self.events[:-1]):
            with self.assertRaises(ValueError):
                analyze(self.commands, events)
        self.events[8][3] = 102
        with self.assertRaises(ValueError):
            analyze(self.commands, self.events)

    def test_archive_contains_complete_pairs_and_confirmed_exits(self):
        path = Path(__file__).resolve().parents[2] / "docs/vodka-control.json.gz"
        with gzip.open(path, "rt") as archive:
            windows = json.load(archive)
        self.assertEqual(set(windows), {"before", "after"})
        for name, trial in windows.items():
            rows = analyze(**trial)
            self.assertEqual(len(rows), 24)
            for row in rows[1::2]:
                if name == "before":
                    self.assertGreater(row["confirm_us"], 30000)
                else:
                    self.assertLess(row["confirm_us"], 100)

    def test_packaged_exits_match_portrait_before_stow(self):
        docs = Path(__file__).resolve().parents[2] / "docs"
        data = json.loads((docs / "vodka-exit-traces.json").read_text())
        self.assertEqual(len(data["vod"]), 40)
        for row in data["vod"][1::2]:
            self.assertIn("stowed", row)
            self.assertFalse(row["camera_only"])
            self.assertGreater(row["observer"][1], 0)
        events = control_response.analyze(data)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vodka-exit-summary.csv"
            control_response.write(path, list(control_response.summary(events)))
            self.assertEqual(path.read_bytes(), (docs / path.name).read_bytes())

    def test_disposable_build(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "probe"
            prepare(copy)
            with self.assertRaises(FileExistsError):
                prepare(copy)
            src = Path("vodka/asi/src/lib.rs")
            self.assertIn("IFRUIT_BENCH_CSV", (copy / src).read_text())
            self.assertNotIn("bench_point", (Path(__file__).resolve().parents[2] / src).read_text())
