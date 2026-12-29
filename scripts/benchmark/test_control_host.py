import csv
from pathlib import Path
import unittest

from control_host import correlate


class DesktopControlTests(unittest.TestCase):
    def setUp(self):
        self.open = dict(action="open", before=2, after=3, start=100, status=150, jpeg=160, timed=True)
        self.exit = dict(action="exit", before=3, after=4, start=200, status=280, jpeg=270, timed=False)
        self.camera = dict(route=3, arrival_us=159, published_us=1000)
        self.portrait = dict(route=4, arrival_us=269, published_us=0)

    def test_first_complete_picture_on_each_route(self):
        result = correlate([self.open, self.exit],
                           [self.camera, dict(self.camera, arrival_us=185), self.portrait])
        self.assertEqual([r["observer_us"] for r in result], [59, 69])
        self.assertEqual([r["status_us"] for r in result], [50, 80])
        self.assertEqual([r["start_us"] for r in result], [0, 100])

    def test_incomplete_pair_and_ambiguous_receipt(self):
        commands = [self.open, self.exit]
        frames = [self.camera, self.portrait]
        for bad in [[], [self.open], [self.open, dict(self.exit, before=2)],
                    [self.open, dict(self.exit, timed=True)], [dict(self.open, status=205), self.exit]]:
            with self.assertRaises(ValueError):
                correlate(bad, frames)
        for bad in [frames[1:], frames + [self.camera], [self.camera, dict(self.portrait, published_us=1)],
                    [dict(self.camera, arrival_us=85), self.portrait]]:
            with self.assertRaises(ValueError):
                correlate(commands, bad)

    def test_recorded_pairs(self):
        for game in ("pg", "vod"):
            path = Path(__file__).resolve().parents[2] / "docs" / f"control-host-{game}.csv"
            with path.open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 20)
            for i, row in enumerate(rows):
                self.assertEqual(int(row["command"]), i+1)
                self.assertEqual(row["action"], "exit" if i % 2 else "open")
                self.assertGreater(min(int(row[k]) for k in ("status_us", "jpeg_us", "observer_us")), 0)
                if i % 2:
                    self.assertEqual(rows[i-1]["after"], row["before"])
