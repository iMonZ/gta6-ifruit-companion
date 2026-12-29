import unittest
from pathlib import Path

from gyro_summary import check, score, summarize


class ReplaySummaryTests(unittest.TestCase):
    def test_untracked_holds_do_not_appear_still(self):
        rows = [{"kind": "cold", "path": value} for value in ["0", "3", "", "1"]]
        rows += [{"kind": "warm", "path": value} for value in ["0", "3", "2", "1"]]
        result = score(rows, "", "elapsed_ms")
        self.assertEqual(result["cold_px"], "")
        self.assertEqual(result["warm_px"], 3)
        self.assertEqual(result["valid_150"], 0)
        self.assertEqual(result["speed_150"], "")

    def test_duplicate_order_cannot_replace_missing_order(self):
        with self.assertRaises(ValueError):
            check([{"order": "A"}] * 2, ("order",), [("A",), ("B",)], "delivery")

    def test_timestamp_exception_is_visible_on_every_timeline(self):
        prefix = Path(__file__).resolve().parents[2] / "docs/camera-pan"
        rows = list(summarize(prefix, 100))
        self.assertEqual(len(rows), 12)
        for r in rows:
            exceptional = (r["game"], r["device"]) == ("PengVIn", "REDMAGIC")
            self.assertEqual(r["outside_100us"], int(exceptional))
        self.assertEqual(sum(r["gaps"] for r in rows if r["timeline"] == "video"), 28)

    def test_previous_study_keeps_untracked_pan_in_delivery(self):
        prefix = Path(__file__).resolve().parents[2] / "docs/camera-wifi"
        rows = list(summarize(prefix, 100))
        self.assertEqual(len(rows), 12)
        rm = next(r for r in rows if (r["game"], r["device"], r["timeline"])
                  == ("PengVIn", "REDMAGIC", "video"))
        self.assertEqual(rm["outside_100us"], "")
        self.assertEqual((rm["frames"], rm["gaps"]), (1062, 3))
        self.assertEqual((rm["speed_300"], rm["valid_300"]), (25.85, 3))
        self.assertEqual((rm["cold_px"], rm["warm_px"]), (35.85, 33.89))
        self.assertEqual(len(list(summarize(prefix, 0))), 8)
