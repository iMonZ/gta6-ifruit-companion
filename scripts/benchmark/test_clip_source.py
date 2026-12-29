import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

try:
    from PIL import Image
except ModuleNotFoundError as error:
    raise unittest.SkipTest("Camera replay needs Pillow") from error

from clip_source import native_pictures, part


class NativeReplay(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        buf = io.BytesIO()
        Image.new("RGB", (512, 1024), "#1584aa").save(buf, "JPEG")
        self.body = buf.getvalue()[2:]

    def jpeg(self, us):
        return part(self.body, us).split(b"\r\n\r\n")[1][:-2]

    def test_preserves_compressed_bytes_with_new_markers(self):
        image = self.jpeg(12345).replace(b"IFRT1:00000031", b"IFRT1:00000002")
        (self.folder / "000.jpg").write_bytes(image)
        pictures = native_pictures(self.folder)
        self.assertEqual(part(next(pictures), 20), part(self.body, 20))
        with self.assertRaises(ValueError):
            next(pictures)

    def test_rejects_route_change_reordered_time_or_truncation(self):
        (self.folder / "000.jpg").write_bytes(self.jpeg(3))
        for bad in [self.jpeg(4).replace(b"IFRT1:00000031", b"IFRT1:00000002"),
                    self.jpeg(3), self.jpeg(2), self.jpeg(4)[:-6], self.body]:
            (self.folder / "001.jpg").write_bytes(bad)
            with self.assertRaises(ValueError):
                list(native_pictures(self.folder))
