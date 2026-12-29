import io
import unittest
from pathlib import Path

from playback_charge import extract, measure, paired_changes, study


def readings():
    return [[100, 2000 + i * 5001, 125 * i, 0, 2000000 - 1000 * (i // 6),
             -(2**63), -155000, 306] for i in range(29)]


def window(rows):
    return extract((" ".join(map(str, row)) for row in rows), 2000)


class PlaybackChargeTest(unittest.TestCase):
    def test_overlapping_dumps_and_relative_time(self):
        data = readings()
        rows = window(data[:12] + data)
        self.assertEqual(rows[0][:2], (5001, 0))
        result = measure(rows)
        self.assertAlmostEqual(result["seconds"], 120.024)
        self.assertEqual(result["charge_mAh"], 4)
        self.assertEqual(result["median_mA"], 155)
        self.assertEqual(result["q1_mA"], 155)
        self.assertEqual(result["q3_mA"], 155)

    def test_insufficient_updates_or_missing_current(self):
        for count in (0, 1):
            rows = readings()
            for i, row in enumerate(rows):
                row[4] = 2000000 - 1000 * count * (i >= 12)
                row[6] = -2147483648
            result = measure(window(rows))
            self.assertEqual(result["drops"], count)
            self.assertIsNone(result["charge_mAh"])
            self.assertIsNone(result["median_mA"])

    def test_invalid_player_or_counter(self):
        for index, value in [(0, 300), (2, 100), (3, 1), (4, -1), (4, 2000001)]:
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                data = readings()
                data[12][index] = value
                window(data)

    def test_missing_conflicting_or_swapped_samples(self):
        data = readings()
        for bad in (data[:22], data[2:], data[:7] + data[8:], data + [[*data[4][:-1], 400]]):
            with self.assertRaises(ValueError):
                window(bad)
        rows = window(data)
        rows[1], rows[2] = rows[2], rows[1]
        with self.assertRaises(ValueError):
            measure(rows)

    def test_field_matrix(self):
        lines = (Path(__file__).resolve().parents[2] / "docs/playback-charge.csv").read_text()
        results = study(io.StringIO(lines))
        self.assertEqual(len(results), 8)
        changes = {(r, p): row for r, p, row in paired_changes(results)}
        self.assertEqual({key: round(row["median_mA"]) for key, row in changes.items()}, {
            ("PengVIn", "Fold7"): 112, ("PengVIn", "REDMAGIC"): 102,
            ("Vodka", "Fold7"): 143, ("Vodka", "REDMAGIC"): 87,
        })
        self.assertTrue(all(row["charge_mAh"] is None for row in changes.values()))
        self.assertAlmostEqual(results["PengVIn", "Fold7", "Fold7"]["charge_mAh"], 13.2)
        self.assertAlmostEqual(results["Vodka", "Fold7", "Fold7"]["charge_mAh"], 13.2)
        for invalid in (lines.replace("uAh", "mAh"), "\n".join(lines.splitlines()[:-25]),
                        lines + lines.splitlines()[1] + "\n"):
            with self.assertRaises(ValueError):
                study(io.StringIO(invalid))
