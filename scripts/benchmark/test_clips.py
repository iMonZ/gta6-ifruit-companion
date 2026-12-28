import unittest

from clips import inspect_clip


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.stream = dict(codec_name="h264", width=512, height=512, duration="0.8")
        self.samples = [dict(pts_time=t, flags="K" if t == 0 else "") for t in [0, .125, .375, .75]]

    def test_vfr(self):
        self.assertEqual(inspect_clip([self.stream], self.samples),
                         dict(frames=4, seconds=.8, fps=5, median_ms=250,
                              p95_ms=375, max_ms=375, over250=1))

    def test_rejects_non_camera_media(self):
        for tracks in [[], [self.stream, {}], [dict(self.stream, height=1024)]]:
            with self.assertRaises(ValueError):
                inspect_clip(tracks, self.samples)
        for pts in [[], self.samples[1:], self.samples[::-1], self.samples + [self.samples[-1]],
                    self.samples + [dict(pts_time="nan")]]:
            with self.assertRaises(ValueError):
                inspect_clip([self.stream], pts)
