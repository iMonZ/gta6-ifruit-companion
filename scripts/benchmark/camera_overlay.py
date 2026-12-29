"""Build benchmark-only variants of the native relay without editing its source."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


NATIVE = Path(__file__).resolve().parents[2] / 'pengvin/ifruit-companion/native'


def overlay_build(binary, edits, name_prefix):
    if sys.platform != 'linux':
        raise SystemExit('This experiment needs Linux TCP sockets')
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        mapping = {}
        for name, old, new in edits:
            source = NATIVE / name
            # One experiment can instrument several places in the same file.
            target = root / name
            text = (target if target.exists() else source).read_text()
            if text.count(old) != 1:
                raise ValueError(f'Review {name} before instrumenting the camera')
            target.write_text(text.replace(old, new))
            mapping[str(source)] = str(target)
        for suffix in ('', '_test'):
            probe = Path(__file__).resolve().with_name(f'{name_prefix}{suffix}.go.in')
            mapping[str(NATIVE / f'{name_prefix}_linux{suffix}.go')] = str(probe)
        overlay = root / 'overlay.json'
        overlay.write_text(json.dumps({'Replace': mapping}))
        subprocess.run(['go', 'test', '-race', '-overlay', overlay, '.'], cwd=NATIVE, check=True)
        subprocess.run(['go', 'build', '-overlay', overlay, '-o', binary.resolve(), '.'],
                       cwd=NATIVE, check=True)
