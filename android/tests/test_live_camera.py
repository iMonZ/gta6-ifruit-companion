"""Local checks for Camera Pro's device test assertions. No ADB calls."""
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import camera_emulator
import emulator
import live_camera


class PairingTarget(unittest.TestCase):
    @patch('live_camera.urllib.request.urlopen')
    def test_require_matching_secure_listener(self, request):
        for actual, expected, ok in [('host:9768', 'https://host:9768', True),
                                     ('host:9768', 'http://host:9768', False),
                                     ('host:9768', 'https://host:9769', False),
                                     ('', 'https://', False)]:
            with self.subTest(actual=actual, expected=expected):
                request.return_value = io.BytesIO(('{"android":{"address":"' + actual + '"}}').encode())
                if ok:
                    live_camera.check_target('http://127.0.0.1:18767', expected)
                else:
                    with self.assertRaises(ValueError):
                        live_camera.check_target('http://127.0.0.1:18767', expected)


class ScreenCapture(unittest.TestCase):
    @patch("emulator.adb")
    def test_multiple_display_warning_before_png(self, adb):
        buffer = io.BytesIO()
        Image.new("RGB", (8, 4), "red").save(buffer, "PNG")
        png = buffer.getvalue()
        warning = b"[Warning] Multiple displays were found, but no display id was specified!\n"
        for data in (png, warning + png):
            adb.return_value = data
            self.assertEqual(emulator.screenshot().getpixel((2, 1)), (255, 0, 0))
            self.assertEqual(emulator.screen_png(), png)
        for broken in (warning, b"unexpected" + png, warning + b"x" * 4096 + png):
            adb.return_value = broken
            with self.assertRaises(ValueError):
                emulator.screen_png()


class SetupLayout(unittest.TestCase):
    @patch('live_camera.views')
    def test_wait_for_consecutive_stable_controls(self, views):
        def layout(y):
            return {'connectBtn': {'bounds': '[1,2][3,4]'},
                    'chkHaptics': {'bounds': f'[1,{y}][3,9]'}}

        views.side_effect = [layout(1), layout(4), {}, layout(4), layout(6), layout(6)]
        self.assertEqual(live_camera.stable_setup(), layout(6))
        self.assertEqual(views.call_count, 6)
        views.side_effect = [layout(i) for i in range(6)]
        with self.assertRaisesRegex(AssertionError, 'did not settle'):
            live_camera.stable_setup()


class RecordingDetails(unittest.TestCase):
    def test_hold_boundary_and_rounding(self):
        samples = [0, .25, .5, .750001, 1.250001]
        text = ('Recording details\n5 frames over 1.25 seconds\n'
                'Longest frame interval 500 ms at 0.75 s\n'
                'Intervals over 250 ms · 2\nExtra time beyond 250 ms · 250 ms')
        self.assertEqual(camera_emulator.check_details(text, samples), .5)
        for original, replacement in [('5 frames', '6 frames'), ('1.25', '1.35'),
                                      ('500 ms', '200 ms'), ('· 2\n', '· 20\n'),
                                      ('· 250 ms', '· 252 ms')]:
            with self.subTest(original=original), self.assertRaises(AssertionError):
                camera_emulator.check_details(text.replace(original, replacement), samples)

    def test_no_intervals(self):
        text = ('Recording details\n3 frames over 0.50 seconds\n'
                'Longest frame interval 250 ms at 0.00 s\nNo intervals over 250 ms')
        self.assertEqual(camera_emulator.check_details(text, [0, .25, .5]), .25)
        with self.assertRaises(AssertionError):
            camera_emulator.check_details(text.replace('No intervals', 'Intervals'), [0, .25, .5])

    @patch('live_camera.time.sleep')
    @patch('live_camera.emulator.screenshot')
    @patch('live_camera.subprocess.check_output')
    def test_replay_checks_visible_pixels(self, ffmpeg, capture, _sleep):
        layout = '<node class="android.widget.VideoView" bounds="[12,10][76,74]"/>'
        reference = Image.new('RGB', (64, 64))
        reference.paste('white', (0, 0, 32, 64))
        ffmpeg.return_value = reference.tobytes()
        screen = Image.new('RGB', (90, 90))
        capture.return_value = screen
        with self.assertRaisesRegex(AssertionError, 'Replay image mismatch'):
            live_camera.check_picture(Path('black.mp4'), layout)
        screen.paste(reference.rotate(180), (12, 10))
        with self.assertRaisesRegex(AssertionError, 'Replay image mismatch'):
            live_camera.check_picture(Path('inverted.mp4'), layout)
        screen.paste(reference, (12, 10))
        live_camera.check_picture(Path('match.mp4'), layout)


class SeekChecks(unittest.TestCase):
    def test_midpoint_uses_timestamps_and_distinguishes_the_opening(self):
        first = bytes([0, 180, 0, 180]) * 1024
        target = bytes([0, 0, 180, 180]) * 1024
        # Frame-count midpoint is still near the start of this uneven recording.
        frames = [first, first, first, first, target, first]
        stamps = [0, .12, .20, .39, 1.98, 3.8]
        self.assertEqual(live_camera.match_seek(stamps, frames, 2, target), (4, 1, 0))
        for image in (first, bytes(4096), target[::-1]):
            with self.assertRaises(AssertionError):
                live_camera.match_seek(stamps, frames, 2, image)
        with self.assertRaises(AssertionError):
            live_camera.match_seek(stamps, frames[:-1], 2, target)
        with self.assertRaises(AssertionError):
            live_camera.match_seek(stamps, [target] * 6, 2, target)
        with self.assertRaises(AssertionError):
            live_camera.match_seek(stamps, frames, .2, target)

    def test_inside_long_hold_only_the_nearest_picture_is_eligible(self):
        opening = bytes([0, 180, 0, 180]) * 1024
        before = bytes([0, 0, 180, 180]) * 1024
        after = bytes([180, 180, 0, 0]) * 1024
        stamps = [0, 1.5, 2.7, 3.8]
        frames = [opening, before, after, opening]
        self.assertEqual(live_camera.match_seek(stamps, frames, 2, before), (1, 1, 0))
        with self.assertRaises(AssertionError):
            live_camera.match_seek(stamps, frames, 2, after)

    def test_gap_affordance_belongs_to_this_file(self):
        layout = '<node resource-id="com.gta6.ifruit:id/clipGap" text="Review gap at 0:00.2"/>'
        live_camera.check_gap([0, .25, .75, 1.25], layout)
        live_camera.check_gap([0, .25, .5], '<node/>')
        with self.assertRaises(AssertionError):
            live_camera.check_gap([0, .25, .5], layout)
        with self.assertRaises(AssertionError):
            live_camera.check_gap([0, .25, .51], '<node/>')
        with self.assertRaises(AssertionError):
            live_camera.check_gap([0, .25, .75, 1.3], layout)


if __name__ == '__main__':
    unittest.main()
