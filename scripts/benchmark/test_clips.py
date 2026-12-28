import io
import unittest

from clips import inspect_clip, motion_pairs


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.stream = dict(codec_name="h264", width=512, height=512, duration="0.8")
        self.samples = [dict(pts_time=t, flags="K" if t == 0 else "") for t in [0, .125, .375, .75]]

    def test_vfr(self):
        self.assertEqual(inspect_clip([self.stream], self.samples),
                         dict(frames=4, seconds=.8, fps=5, median_ms=250,
                              p95_ms=375, max_ms=375, over250=1, excess250_ms=125))

    def test_stall_time_counts_only_excess_between_presentations(self):
        # 0.55 - 0.3 is slightly greater than 0.25 in binary floating point.
        frames = [dict(pts_time=str(t), flags="K" if t == 0 else "")
                  for t in [0, .3, .55, .800001, 1.200001]]
        stats = inspect_clip([dict(self.stream, duration='2.0')], frames)
        self.assertEqual(stats['over250'], 3)
        self.assertEqual(stats['excess250_ms'], 200.001)

    def test_rejects_non_camera_media(self):
        for tracks in [[], [self.stream, {}], [dict(self.stream, height=1024)]]:
            with self.assertRaises(ValueError):
                inspect_clip(tracks, self.samples)
        for pts in [[], self.samples[1:], self.samples[::-1], self.samples + [self.samples[-1]],
                    self.samples + [dict(pts_time="nan")]]:
            with self.assertRaises(ValueError):
                inspect_clip([self.stream], pts)

    def test_motion_threshold_and_frame_count(self):
        pictures = b"".join(bytes([level]) * 1024 for level in [0, 3, 7, 7, 0])
        self.assertEqual(motion_pairs(io.BytesIO(pictures), 5), 2)
        for bad in [pictures[:-1], pictures + b"x"]:
            with self.assertRaises(ValueError):
                motion_pairs(io.BytesIO(bad), 5)
