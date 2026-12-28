"""Linux integration tests for the optional RAM capture tools."""

import io
import os
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from analyze import active_pairs, gaps, stages, waits
from ram_capture import (
    BOTTOM,
    FRAME_BYTES,
    HEIGHT,
    MAX_FRAMES,
    TOP,
    WIDTH,
    create_session,
    record_strip,
    require_tmpfs,
    session,
    trial,
)
from read_strip import decode, read_trial, record_symbol


def clock_crop(stamp):
    pixels = np.full((HEIGHT, WIDTH, 3), 90, np.uint8)
    pixels[:, 100] = (0, 255, 0)
    pixels[:, 450] = (255, 0, 0)
    pixels[110:130, 101:450] = 0
    for bit in range(32):
        x = round(100 + 350 * (0.027 + 0.946 * (bit + 0.5) / 32))
        if (stamp >> (31 - bit)) & 1:
            pixels[110:130, x - 5 : x + 6] = 127
            pixels[110:130, x - 4 : x + 5] = 255
    return pixels


class CaptureTests(unittest.TestCase):
    def test_clock_on_dark_background_near_bottom_of_crop(self):
        stamp = 142922692
        rgb = clock_crop(stamp)
        shifted = np.roll(rgb, 44, axis=0)
        shifted[np.all(shifted == 90, axis=2)] = 21
        shifted[np.all(shifted == 0, axis=2)] = 12
        value, contrast = decode(shifted[TOP:BOTTOM], leader_tolerance=5)
        self.assertEqual(value, stamp)
        self.assertGreaterEqual(contrast, 25)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="/dev/shm")
        self.addCleanup(temp.cleanup)
        self.root = create_session(temp.name)
        env = patch.dict(os.environ, BENCH_TMPFS=str(self.root))
        env.start()
        self.addCleanup(env.stop)

    def test_private_exclusive_trials(self):
        self.assertEqual(session(), self.root)
        with self.assertRaises(ValueError):
            trial("../escape")
        trial("one")
        with self.assertRaises(FileExistsError):
            trial("one")
        self.root.chmod(0o755)
        with self.assertRaises(PermissionError):
            session()

    def test_no_disk_fallback(self):
        with patch("ram_capture.subprocess.check_output", return_value="ext4\n"):
            with self.assertRaises(RuntimeError):
                require_tmpfs(self.root)
        with patch("ram_capture.shutil.disk_usage") as usage:
            usage.return_value.free = MAX_FRAMES * FRAME_BYTES
            with self.assertRaises(OSError):
                trial("too-full")

    def test_exact_crop(self):
        rgb = clock_crop(0x41235CFE)
        stream = io.BytesIO()
        record_strip(stream, b"P6\n570 240\n255\n" + rgb.tobytes())
        self.assertEqual(stream.getvalue(), rgb[TOP:BOTTOM].tobytes())
        stamp, margin = decode(rgb[TOP:BOTTOM])
        self.assertEqual(stamp, 0x41235CFE)
        self.assertGreaterEqual(margin, 25)
        self.assertIsNone(decode(np.zeros_like(rgb[TOP:BOTTOM])))

    def test_bounded_stream(self):
        stream = io.BytesIO()
        with self.assertRaises(ValueError):
            record_strip(stream, b"P6\n570 240\n255\nshort")
        stream.seek(MAX_FRAMES * FRAME_BYTES)
        with self.assertRaises(BufferError):
            record_strip(stream, b"")

    def test_repeats_and_exact_stamps(self):
        d = trial("replay")
        net = self.root / "net" / d.name
        net.mkdir()
        (net / "avc").write_text("BenchAvc: input 12345 12450 12451000\n")
        (d / "time").write_text(
            "clock 100 120 110\n" * 3
            + "frame 0 12490 12500\nframe 1 13490 13500\nframe 2 13510 13520\n"
            + "clock 500 530 515\n" * 3
        )
        with self.assertRaises(ValueError):
            (d / "strip.rgb").write_bytes(b"truncated")
            read_trial(d.name)
        with (d / "strip.rgb").open("wb") as f:
            for value in [12345, 12345, 12346]:
                record_strip(f, b"P6\n570 240\n255\n" + clock_crop(value).tobytes())
        read_trial(d.name)
        rows = np.loadtxt(d / "age.csv", delimiter=",")
        self.assertEqual(list(rows[:, 2]), [150, 1150])
        (d / "strip.rgb").unlink()
        with (d / "symbols").open("w") as f:
            for value in [12345, 12345, 12346]:
                record_symbol(f, b"P6\n570 240\n255\n" + clock_crop(value).tobytes())
        read_trial(d.name)
        np.testing.assert_array_equal(rows, np.loadtxt(d / "age.csv", delimiter=","))
        (d / "symbols").write_text("12345 40\n")
        with self.assertRaises(ValueError):
            read_trial(d.name)
        timing = stages(
            rows,
            dict(
                input=[("12345", "12450", "12451000")],
                output=[("12451000", "12465", "5000")],
            ),
        )
        self.assertEqual(timing.tolist(), [[15], [30], [45]])


class StallTests(unittest.TestCase):
    def test_transport_switch_is_not_an_arrival_stall(self):
        udp = [0, 140, 30200, 30201]
        tcp = [210, 330, 30190, 30400]
        self.assertEqual(list(active_pairs(udp, tcp)), [0, 2])
        self.assertEqual(list(active_pairs(tcp, udp)), [0, 1])
        self.assertEqual(list(active_pairs(udp, [])), [0, 1, 2])

    def test_ingress_and_overlapping_waits(self):
        self.assertEqual(gaps([0, 100, 201, 205]), [(100, 201)])
        self.assertEqual(
            waits([(0, 130), (100, 250), (252, 360), (362, 462)]),
            [(0, 250), (252, 360)],
        )


if __name__ == "__main__":
    unittest.main()
