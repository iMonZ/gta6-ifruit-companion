"""Build a Linux test relay that coalesces JPEGs while TCP is backed up."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


NATIVE = Path(__file__).resolve().parents[2] / 'pengvin/ifruit-companion/native'


def build(binary):
    if sys.platform != 'linux':
        raise SystemExit('This experiment needs Linux TCP sockets')
    edits = {
        'camera_flow.go': ('type cameraFlow struct {',
                           'type cameraFlow struct {\n outstanding func() int'),
        'stream.go': ('s.current = part.part', 's.current = s.fresher(part).part'),
        'relay.go': ('_ = tcp.SetWriteBuffer(48 << 10)',
                     '_ = tcp.SetWriteBuffer(48 << 10)\n'
                     'if flow != nil && flow.adaptive && c.secure {\n'
                     '    flow.outstanding = outstandingCamera(tcp)\n}'),
    }
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        mapping = {}
        for name, (old, new) in edits.items():
            source = NATIVE / name
            text = source.read_text()
            if text.count(old) != 1:
                raise ValueError(f'Review {name} before instrumenting the camera')
            (root / name).write_text(text.replace(old, new))
            mapping[str(source)] = str(root / name)
        for suffix in ('', '_test'):
            probe = Path(__file__).resolve().with_name(f'camera_ack{suffix}.go.in')
            mapping[str(NATIVE / f'camera_ack_linux{suffix}.go')] = str(probe)
        overlay = root / 'overlay.json'
        overlay.write_text(json.dumps({'Replace': mapping}))
        subprocess.run(['go', 'test', '-race', '-overlay', overlay, '.'], cwd=NATIVE, check=True)
        subprocess.run(['go', 'build', '-overlay', overlay, '-o', binary.resolve(), '.'],
                       cwd=NATIVE, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    build(parser.parse_args().binary)
