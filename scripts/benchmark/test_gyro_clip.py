import unittest

try:
    import cv2
except ModuleNotFoundError as error:
    if error.name != "cv2":
        raise
    raise unittest.SkipTest("Picture tracking needs OpenCV") from error

import numpy as np

from gyro_clip import gaps, match, measure
from gyro_picture import translation


class ClipTimingTest(unittest.TestCase):
    def setUp(self):
        self.frames = [dict(route=2, published_us=t, arrival_us=t + 900)
                       for t in (3000, 43000, 83000, 123000)]
        self.samples = [
            dict(route=2, published_us=3000, received_us=70000, pts_us=40000),
            dict(route=2, published_us=123000, received_us=195000, pts_us=160000),
        ]
        self.times = [0, 40000, 160000]

    def test_skipped_pictures_are_not_compared(self):
        frames = self.frames + [dict(self.frames[0], route=3)]
        self.assertEqual(match(frames, self.samples, [0, 40001, 159930]),
                         [(3900, 3000, 70000, 40001), (123900, 123000, 195000, 159930)])

    def test_refuse_missing_duplicate_or_changed_source(self):
        for frames in (self.frames[1:], self.frames + self.frames[:1]):
            with self.assertRaises(ValueError):
                match(frames, self.samples, self.times)
        self.samples[1]["route"] = 3
        with self.assertRaises(ValueError):
            match(self.frames, self.samples, self.times)

    def test_refuse_clock_and_queue_mismatches(self):
        for times in ([0, 40000], [1, 40000, 160000], [0, 40000, 160101]):
            with self.assertRaises(ValueError):
                match(self.frames, self.samples, times)
        self.samples[1]["received_us"] = 69999
        with self.assertRaises(ValueError):
            match(self.frames, self.samples, self.times)

    def test_ignore_independent_motion_above_subject(self):
        before = np.random.default_rng(12).integers(0, 255, (512, 512), dtype=np.uint8)
        after = np.roll(before, 2, axis=1)
        after[:290] = np.roll(before[:290], -4, axis=1)
        shift, count = translation(before, after, top=336)
        self.assertGreater(count, 100)
        self.assertAlmostEqual(shift[0], 2, delta=.1)
        with self.assertRaises(ValueError):
            translation(before, after, top=-10)

    def test_initial_pause_has_no_matching_source_interval(self):
        pairs = [(3900, 3000, 300000, 250001), (123900, 123000, 301000, 500001)]
        pauses = list(gaps(self.frames, pairs, 2))
        self.assertEqual(len(pauses), 1)
        self.assertEqual(pauses[0]["frame"], 0)
        self.assertIsNone(pauses[0]["intermediate"])

    def test_presentation_gap_independent_of_burst_arrival(self):
        pairs = [(3900, 3000, 70000, 40000), (123900, 123000, 71000, 310000)]
        pauses = list(gaps(self.frames, pairs, 2))
        self.assertEqual(pauses, [dict(frame=1, begin_ms=40, interval_ms=270,
                                       arrival_gap_ms=1, intermediate=2, max_source_gap_ms=40)])
        self.frames[1]["route"] = 3
        with self.assertRaises(ValueError):
            list(gaps(self.frames, pairs, 2))

    def test_failed_tracking_is_never_counted_as_still(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from pathlib import Path
        from unittest.mock import patch

        pairs = match(self.frames, self.samples, self.times)
        frame = np.zeros((512, 512, 3), np.uint8)
        with patch("gyro_clip.cv2.VideoCapture") as capture, patch("gyro_clip.read_frame") as read:
            reader = capture.return_value
            read.return_value = frame[:, :, 0]
            reader.read.side_effect = [(True, frame)] * 3
            with self.assertRaises(ValueError):
                list(measure(Path(), "test", pairs, 24))
            reader.release.assert_called_once()
            reader.read.side_effect = [(True, frame)] * 3 + [(False, None)]
            with redirect_stderr(StringIO()):
                row, = measure(Path(), "test", pairs, 24, mark_untracked=True)
            self.assertIsNone(row["clip_x"])
            self.assertEqual(row["clip_tracks"], 0)
            self.assertIsNone(row["source_y"])
