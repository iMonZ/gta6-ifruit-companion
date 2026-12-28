"""Build a disposable camera relay with bounded per-viewer history, never a release."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parents[2] / 'pengvin/ifruit-companion/native'


def patch(text):
    for match, addition in [
        ('type videoBody struct {', 'history *cameraHistory'),
        ('capacity), done: make(chan struct{})}', 'if camera && flow != nil { s.history = new(cameraHistory) }'),
        ('now := time.Now()', 'if s.history != nil { s.history.see(picture{part, now}, route) }'),
        ('s.current = part.part', 'if s.history != nil { s.current = s.history.choose(part) }'),
    ]:
        if text.count(match) != 1:
            raise ValueError('Review stream.go before applying instrumentation')
        text = text.replace(match, match + '\n' + addition)
    return text


def build(binary):
    source = NATIVE / 'stream.go'
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        (temp / 'stream.go').write_text(patch(source.read_text()))
        mapping = {str(source): str(temp / 'stream.go')}
        for suffix in ('', '_test'):
            name = 'camera_history' + suffix + '.go'
            probe = Path(__file__).resolve().with_name(name + '.in')
            mapping[str(NATIVE / name)] = str(probe)
        spec = temp / 'overlay.json'
        spec.write_text(json.dumps({'Replace': mapping}))
        subprocess.run(['go', 'test', '-race', '-overlay', spec, '.'], cwd=NATIVE, check=True)
        subprocess.run(['go', 'build', '-overlay', spec, '-o', binary.resolve(), '.'],
                       cwd=NATIVE, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    build(parser.parse_args().binary)
