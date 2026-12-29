"""Regression checks for the on-foot first-tap measurements."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from control_response import analyze, summary, write
from wake_report import summarize

DOCS = Path(__file__).resolve().parents[2] / "docs"


class WakeStudyTests(unittest.TestCase):
    def test_attempts(self):
        with (DOCS / "bogdy-wake.csv").open() as file:
            rows = list(csv.DictReader(file))
        counts = [(r["guard_ms"], r["phase"], r["attempts"], r["opened"], r["exited"])
                  for r in summarize(rows)]
        self.assertEqual(counts, [
            (0, "sweep", 12, 4, 4),
            (350, "sweep", 12, 12, 12), (350, "immediate", 10, 8, 8),
            (600, "sweep", 12, 12, 11), (600, "immediate", 10, 9, 9),
            (600, "delayed", 20, 20, 20),
            (900, "sweep", 12, 11, 11), (900, "immediate", 20, 20, 20),
        ])
        schedule = [0, 150, 350, 50, 250, 100, 100, 250, 50, 350, 150, 0]
        for guard in (0, 350, 600, 900):
            run = [row for row in rows if int(row["guard_ms"]) == guard]
            self.assertEqual([int(r["trial"]) for r in run], list(range(1, len(run)+1)))
            self.assertEqual([int(r["delay_ms"]) for r in run[:12]], schedule)
            routes = set()
            for r in run:
                first, tap = int(r["first_us"]), int(r["tap_us"])
                self.assertGreater(first, 0)
                self.assertGreater(tap, first)
                if guard:
                    self.assertLess(0, int(r["waiting_us"]))
                    self.assertLess(int(r["waiting_us"]), int(r["ready_us"]))
                    self.assertLessEqual(int(r["ready_us"]), tap)
                else:
                    self.assertEqual((r["waiting_us"], r["ready_us"]), ("", ""))
                outcome = r["outcome"]
                self.assertIn(outcome, ("missed", "exit_timeout", "ok"))
                for action, observed in [("open", outcome != "missed"), ("exit", outcome == "ok")]:
                    for suffix in ("route", "status_us", "jpeg_us", "observer_us"):
                        value = r[f"{action}_{suffix}"]
                        if observed:
                            self.assertGreater(int(value), 0)
                        else:
                            self.assertEqual(value, "")
                for key in ("route", "open_route", "exit_route"):
                    if r[key]:
                        self.assertNotIn(r[key], routes)
                        routes.add(r[key])

    def test_stock_vodka(self):
        with (DOCS / "vodka-wake.csv").open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([int(r["trial"]) for r in rows], list(range(1, 23)))
        self.assertTrue(all(r["outcome"] == "ok" and r["guard_ms"] == "900" for r in rows))
        self.assertEqual([r["exited"] for r in summarize(rows)], [12, 10])
        for row in rows:
            self.assertLess(int(row["first_us"]), int(row["ready_us"]))
            self.assertLessEqual(int(row["ready_us"]), int(row["tap_us"]))
            self.assertGreater(min(int(row[key]) for key in ("open_observer_us", "exit_observer_us")), 0)

    def test_fold7_open_and_exit(self):
        data = json.loads((DOCS / "bogdy-wake-traces.json").read_text())
        self.assertEqual(list(data), ["vod"])
        self.assertEqual(len(data["vod"]), 40)
        for sample in data["vod"]:
            self.assertIn("observer", sample)
            self.assertFalse(sample.get("camera_only", False))
        rows = analyze(data)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "summary.csv"
            write(output, list(summary(rows)))
            self.assertEqual(output.read_bytes(), (DOCS / "bogdy-wake-summary.csv").read_bytes())
