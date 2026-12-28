import ctypes.util
import importlib.util
import io
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import unittest

from camera_entropy import compare, inspect, read_pairs


class CameraEntropyTest(unittest.TestCase):
    def test_corrupt_pair_never_counts_as_saving(self):
        header = struct.pack('<BQI', 0, 100, 4)
        sample = header + b'\xff\xd8\xff\xd9'
        for data in (header[:5], header, sample, 2 * sample, header + b'abcd'):
            with self.assertRaises(ValueError):
                list(compare(io.BytesIO(data)))

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'needs Pillow')
    def test_two_equal_dimensions_with_different_pixels_fail(self):
        from PIL import Image

        stream = io.BytesIO()
        for opt, color in enumerate(('white', 'black')):
            output = io.BytesIO()
            Image.new('RGB', (512, 1024), color).save(output, 'JPEG')
            encoded = output.getvalue()
            stream.write(struct.pack('<BQI', opt, 1, len(encoded)) + encoded)
        stream.seek(0)
        with self.assertRaisesRegex(ValueError, 'Image mismatch'):
            list(compare(stream))


@unittest.skipUnless(shutil.which('cargo') and importlib.util.find_spec('PIL'),
                     'requires Rust and Pillow for the host encoders')
class EncoderRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = Path(__file__).with_name('camera-jpeg')
        subprocess.run(['cargo', 'build', '--locked', '--quiet', '--release'], cwd=project, check=True)
        import json
        metadata = subprocess.check_output(['cargo', 'metadata', '--locked', '--no-deps',
                                            '--format-version', '1'], cwd=project)
        cls.binary = Path(json.loads(metadata)['target_directory']) / 'release' / 'camera-jpeg'

    def check_host(self, host):
        import random

        size = 512 * 512
        frames = (bytes(4 * size) + b'\xff' * (4 * size) +
                  bytes(range(256)) * (size // 64) + random.Random(28).randbytes(size * 4))
        for quality in ('35', '62', '90'):
            with self.subTest(host=host, quality=quality):
                out = subprocess.check_output([self.binary, host, quality], input=frames)
                results = list(compare(io.BytesIO(out)))
                self.assertEqual(len(results), 4)
                if host == 'vod':
                    self.assertLess(results[0]['optimized'], results[0]['standard'])
                if shutil.which('jpegtran'):
                    jpeg = next(x for opt, _, x in read_pairs(io.BytesIO(out)) if opt)
                    tagged = (b'\xff\xd8\xff\xef\x00\x10IFRT1:00000001'
                              b'\xff\xef\x00\x14IFTS1:000000000001' + jpeg[2:])
                    info = inspect(tagged)
                    self.assertEqual(info['scans'], 3 if host == 'vod' else 1)
                    self.assertLess(info['optimized'], info['standard'])

    def test_vodka(self):
        self.check_host('vod')

    @unittest.skipUnless(sys.platform.startswith('linux') and ctypes.util.find_library('turbojpeg'),
                         'requires system TurboJPEG on Linux')
    def test_pengvin(self):
        self.check_host('pg')
