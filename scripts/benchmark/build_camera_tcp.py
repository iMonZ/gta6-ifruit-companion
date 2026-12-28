"""Build a Linux-only test relay that reads a local TCP policy for timed HTTPS streams."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

NATIVE = Path(__file__).resolve().parents[2] / 'pengvin/ifruit-companion/native'
HOOK = 'c.flow.Store(flow)'


def build(directory):
    if sys.platform != 'linux':
        raise SystemExit('Requires Linux TCP_CONGESTION')
    directory = directory.resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    selector = directory / 'mode'
    selector.write_text('bbr')
    source = NATIVE / 'relay.go'
    text = source.read_text()
    if text.count(HOOK) != 1:
        raise ValueError('Review the timed-stream handler before instrumenting it')
    instrumented = text.replace(HOOK, HOOK + '\nif c.secure { go watchCameraTCP(c, flow) }')
    probe = (Path(__file__).with_name('camera_tcp.go.in').read_text()
             .replace('SELECTOR_PATH', json.dumps(str(selector))))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        overlay = tmp / 'overlay.json'
        (tmp / 'relay.go').write_text(instrumented)
        (tmp / 'probe.go').write_text(probe)
        overlay.write_text(json.dumps({'Replace': {
            str(source): str(tmp / 'relay.go'),
            str(NATIVE / 'probe_camera_tcp_linux.go'): str(tmp / 'probe.go'),
        }}))
        subprocess.run(['go', 'build', '-overlay', overlay, '-o', directory / 'relay', '.'],
                       cwd=NATIVE, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('new_directory', type=Path)
    build(parser.parse_args().new_directory)
