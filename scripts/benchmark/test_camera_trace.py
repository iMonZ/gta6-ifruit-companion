import io
import unittest

from camera_trace import observe, window


def part(jpeg):
    return (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
            % len(jpeg) + jpeg + b"\r\n")


class CameraTraceTests(unittest.TestCase):
    def test_only_timed_parts_and_no_lookahead(self):
        header = b"\xff\xd8\xff\xef\x00\x10IFRT1:000000AB"
        jpeg = header + b"\xff\xef\x00\x14IFTS1:00000000FFA0\xff\xd9"
        source = io.BytesIO(b"\r\n" + part(header + b"\xff\xd9") + part(jpeg)[:-2])
        row, = observe(source)
        self.assertEqual(row[1:], (171, 65440, len(jpeg)))

    def test_bounded_parts(self):
        for body in (b"Content-Length: 524289\r\n", part(b"hello")[:-3],
                     b"Content-Length: 2\r\nContent-Length: 2\r\n", b"A" * 5000):
            with self.assertRaises(ValueError):
                list(observe(io.BytesIO(body)))

    def test_arrival_selects_window_but_publication_sets_intervals(self):
        rows = [dict(route=route, arrival_us=at, published_us=pts, bytes=99)
                for route, at, pts in [(1, 0, 9), (2, 10, 1), (2, 11, 41001),
                                       (2, 12, 52001), (2, 13, 1)]]
        self.assertEqual(window(rows, 10, 13),
                         dict(window_s=0, observed=3, host_mean_bytes=99,
                              host_p95_ms=41, host_max_ms=41))
        for start, end in ((0, 13), (10, 14), (10, 11)):
            with self.assertRaises(ValueError):
                window(rows, start, end)
