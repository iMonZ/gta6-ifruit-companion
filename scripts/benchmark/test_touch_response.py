import tempfile
from pathlib import Path
import unittest
import numpy as np
from touch_response import bounds, extract, marker, read_marker, responses


def trial():
    return dict(
        before=[[8, 8.5, 0], [9, 10, 10]],
        after=[[508, 508.5, 500], [509, 510, 510]],
        events=[[60, 63, 76, 0, marker(1)], [270, 274, 287, 5, marker(2)]],
        samples=[
            [t, t + 12, marker(n), 45]
            for t, n in [(12, 0), (28, 0), (136, 1), (160, 1), (385, 2), (410, 2)]
        ],
    )


def strip(n):
    bits = marker(n)
    image = np.zeros((130, 570, 3), dtype=np.uint8)
    image[:, 145:148] = [42, 151, 130]
    image[:, 464:468] = [156, 49, 72]
    for i in range(32):
        left = round(154 + 9.5 * i)
        right = round(154 + 9.5 * (i + 1))
        image[74:103, left:right] = 176 if bits >> (31 - i) & 1 else 14
    return image


class TouchResponseTests(unittest.TestCase):
    def test_optical_codes(self):
        for n in range(32):
            bits = marker(n)
            self.assertEqual(bits >> 28, 0)
            for m in range(n):
                self.assertGreaterEqual((bits ^ marker(m)).bit_count(), 12)
            image = strip(n)
            value, margin = read_marker(image)
            self.assertEqual(bits, value)
            self.assertGreater(margin, 25)
        image.fill(0)
        self.assertEqual(read_marker(image), (-1, 0))
        with self.assertRaises(ValueError):
            marker(32)

    def test_clock_intersection_and_first_sighting(self):
        data = trial()
        self.assertEqual(bounds(data["before"]), (0, 2))
        rows, quality = responses(data)
        self.assertEqual(quality, dict(samples=6, rejected=0, clock_span_ms=2))
        self.assertEqual(rows[0]["response_ms"], 83)
        self.assertEqual(rows[0]["dispatch_ms"], 3)
        self.assertEqual(rows[0]["draw_ms"], 16)
        self.assertEqual(rows[0]["capture_ms"], 12)
        self.assertEqual(rows[0]["earliest_ms"], 0)
        self.assertEqual(rows[0]["latest_ms"], 92)
        data["samples"].insert(2, [107, 119, marker(0), 45])
        data["samples"].insert(3, [120, 132, -1, 0])
        rows, quality = responses(data)
        self.assertEqual(rows[0]["earliest_ms"], 45)
        self.assertEqual(rows[0]["latest_ms"], 92)

    def test_corrupt_or_unconfirmed_marker_does_not_shift_next_tap(self):
        for index, value in ((2, marker(1) ^ 1), (3, 24.9)):
            data = trial()
            data["samples"][2][index] = value
            rows, quality = responses(data)
            self.assertEqual(quality["rejected"], 1)
            self.assertEqual(rows[0]["response_ms"], "")
            self.assertEqual(rows[1]["response_ms"], 122)
        data = trial()
        data["samples"].insert(3, [150, 155, -1, 0])
        self.assertEqual(responses(data)[0][0]["response_ms"], "")

    def test_reject_bad_clocks_stale_marker_and_bad_draw(self):
        for key, row, col, value in (
            ("before", 1, 2, 40),
            ("after", 1, 2, 511),
            ("samples", 0, 3, 20),
            ("samples", 5, 2, marker(1)),
            ("samples", 2, 1, 134),
            ("events", 1, 3, 0),
            ("events", 0, 2, 220),
            ("events", 1, 1, 200),
            ("events", 0, 4, marker(2)),
        ):
            data = trial()
            data[key][row][col] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                responses(data)
        with self.assertRaises(ValueError):
            responses(dict(trial(), after=[[500, 501, 520]]))

    def test_raw_strip_and_origin_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            raw = np.stack([strip(n) for n in (0, 0, 1, 1)])
            raw.tofile(path / "strip.rgb")

            # Phone time is 1 s ahead of desktop time. The probe
            # intersection still has room for quantization error.
            def probes(start):
                return "".join(
                    f"clock {i} {i + 1} {1000 + i // 10 * 10}\n"
                    for i in range(start, start + 64, 2)
                )

            frames = "".join(
                f"frame {n} {a} {a + 10}\n" for n, a in enumerate([100, 120, 240, 260])
            )
            (path / "time").write_text(probes(0) + frames + probes(300))
            (path / "events").write_text(
                f"down 22 1 1154 1156\ndraw 22 1 {marker(1)} 1164 34010\n"
            )
            data = extract(path, 22)
            self.assertEqual(data["events"], [[4, 6, 14, 0, marker(1)]])
            self.assertEqual(responses(data)[0][0]["response_ms"], 91.5)
            with self.assertRaises(ValueError):
                extract(path, 23)
            raw[:3].tofile(path / "strip.rgb")
            with self.assertRaises(ValueError):
                extract(path, 22)
