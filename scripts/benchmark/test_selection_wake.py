"""Preserve all scheduled attempts, including skips and missed taps."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from control_response import analyze, summary, write

DOCS = Path(__file__).resolve().parents[2] / "docs"


class SelectionWakeTests(unittest.TestCase):
    def verify_attempts(self, name, count, failed, skipped):
        with (DOCS / f"wake-selection-{name}.csv").open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([int(r["trial"]) for r in rows], list(range(1, count+1)))
        self.assertEqual([int(r["delay_ms"]) for r in rows],
                         [0, 150, 350, 50, 250, 100, 100, 250, 50, 350, 150, 0] + [0]*(count-12))
        seen = set()
        for i, row in enumerate(rows, 1):
            outcome = "skipped" if i in skipped else "failed" if i in failed else "ok"
            self.assertEqual(row["outcome"], outcome)
            first, waiting, ready, check = (int(row[key]) for key in (
                "first_us", "waiting_us", "ready_us", "check_us"))
            self.assertTrue(0 < waiting < first < ready and check > 0)
            self.assertEqual(float(row["difference"]) >= .075 or check > 100000, outcome == "skipped")
            if outcome == "skipped":
                self.assertEqual(row["tap_us"], "")
            else:
                self.assertGreaterEqual(int(row["tap_us"]), ready + check)
            for action in ("open", "exit"):
                for field in ("route", "jpeg_us", "observer_us"):
                    value = row[f"{action}_{field}"]
                    if outcome == "ok":
                        self.assertGreater(int(value), 0)
                    else:
                        self.assertEqual(value, "")
            for key in ("route", "open_route", "exit_route"):
                if row[key]:
                    self.assertNotIn(row[key], seen)
                    seen.add(row[key])

    def test_pilot(self):
        self.verify_attempts("pilot", 32, [17], [18])

    def test_bogdy(self):
        self.verify_attempts("bogdy", 32, [], [10])

    def test_fold7(self):
        fixed = json.loads((DOCS / "bogdy-wake-traces.json").read_text())["vod"]
        active = json.loads((DOCS / "wake-selection-traces.json").read_text())["vod"]
        self.assertEqual(len(active), 40)
        for row in active:
            self.assertIn("observer", row)
            self.assertFalse(row.get("camera_only", False))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "output.csv"
            write(path, list(summary(analyze({"vod": active}))))
            self.assertEqual(path.read_bytes(), (DOCS / "wake-selection-summary.csv").read_bytes())

        with (DOCS / "wake-selection-fold7.csv").open() as file:
            timings = list(csv.DictReader(file))
        self.assertEqual(len(timings), 40)
        for name, trials in [("fixed", fixed), ("active", active)]:
            pairs = [row for row in timings if row["build"] == name]
            self.assertEqual(len(pairs), 20)
            for i, (pair, trial) in enumerate(zip(pairs, trials[::2]), 1):
                self.assertEqual(int(pair["pair"]), i)
                self.assertEqual(int(pair["extra_ms"]), 0 if i <= 10 else 900)
                self.assertEqual(int(pair["route"]), trial["before"])
                status, phone, down, camera = [int(pair[key]) for key in (
                    "phone_status_ms", "phone_commit_ms", "down_ms", "camera_commit_ms")]
                self.assertTrue(status < phone < down < camera)
                self.assertEqual((down, camera), (trial["events"][0][3], trial["events"][-1][1]))

    def test_stock(self):
        self.verify_attempts("vodka", 22, [], [])
