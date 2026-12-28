"""Check camera JPEG coding without publishing the original pictures."""
import argparse
import csv
import io
from pathlib import Path
import struct
import subprocess
import sys


def pixels(jpeg):
    from PIL import Image
    with Image.open(io.BytesIO(jpeg)) as image:
        if image.format != 'JPEG' or image.size != (512, 1024):
            raise ValueError('Expected a full camera JPEG')
        return image.convert('RGB').tobytes()


def inspect(jpeg):
    """Transcode quantized blocks without changing their values or subsampling."""
    def encode(*args):
        return subprocess.check_output(['jpegtran', '-copy', 'all', *args], input=jpeg)

    if (not jpeg.startswith(b'\xff\xd8\xff\xef\x00\x10IFRT1:')
            or jpeg[20:30] != b'\xff\xef\x00\x14IFTS1:'):
        raise ValueError('Missing route or timestamp')
    plain = encode()
    compact = encode('-optimize')
    if not pixels(jpeg) == pixels(plain) == pixels(compact):
        raise ValueError('Recoding changed a pixel')
    # Separate top-square encodes keep their own headers and tables. The
    # difference includes the effect of the panel on whole-image statistics.
    crop = ('-crop', '512x512+0+0')
    return dict(wire=len(jpeg), standard=len(plain), optimized=len(compact),
                top_standard=len(encode(*crop)), top_optimized=len(encode('-optimize', *crop)),
                scans=jpeg.count(b'\xff\xda'))


def read_pairs(stream):
    while header := stream.read(13):
        if len(header) != 13:
            raise ValueError('Truncated JPEG observation')
        optimized, ns, size = struct.unpack('<BQI', header)
        if optimized > 1 or not 0 < size <= 4 << 20:
            raise ValueError('Invalid JPEG observation')
        data = stream.read(size)
        if len(data) != size or not data.endswith(b'\xff\xd9'):
            raise ValueError('Incomplete picture')
        yield optimized, ns, data


def compare(stream):
    samples = iter(read_pairs(stream))
    for index, first in enumerate(samples):
        second = next(samples, None)
        if second is None or first[0] == second[0]:
            raise ValueError('Missing comparison')
        (_, old_ns, old), (_, new_ns, new) = sorted((first, second))
        if pixels(old) != pixels(new):
            raise ValueError(f'Image mismatch in frame {index}')
        yield dict(frame=index, standard=len(old), optimized=len(new),
                   standard_ns=old_ns, optimized_ns=new_ns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', nargs='+', type=Path, help='Timed JPEGs from one camera route')
    args = parser.parse_args()
    if args.live:
        rows = (dict(frame=i, **inspect(p.read_bytes())) for i, p in enumerate(args.live))
    else:
        rows = compare(sys.stdin.buffer)
    writer = None
    for row in rows:
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row.keys(), lineterminator='\n')
            writer.writeheader()
        writer.writerow(row)
    if writer is None:
        parser.error('No pictures received')


if __name__ == '__main__':
    main()
