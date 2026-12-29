"""Run installers from two trusted local builds on disposable Linux profiles."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile


PENGVIN = 'ifruit-companion-pengvin-linux-x86_64.tar.gz'
VISE = 'ifruit-companion-vodka-vise.zip'
PLUGIN = 'plugins/ifruit-companion.asi'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def unpack(build, dest):
    # These are locally trusted builds. Check for stale/mixed artifacts before
    # executing any installer. An adjacent checksum list cannot establish trust.
    lines = (build / 'SHA256SUMS.txt').read_text().splitlines()
    for name in (PENGVIN, VISE):
        if lines.count(f'{digest(build / name)}  {name}') != 1:
            raise ValueError(f'Missing or inconsistent checksum for {name}')
    with tarfile.open(build / PENGVIN) as package:
        package.extractall(dest, filter='data')
    with zipfile.ZipFile(build / VISE) as package:
        for name in ('install.py', PLUGIN):
            package.extract(name, dest / 'vise')


def payload(path):
    if not path.exists():
        return None
    if path.is_file():
        return digest(path)
    return {p.relative_to(path): digest(p) for p in path.rglob('*') if p.is_file()}


def exercise(work, name, runner=None):
    profile = work / f'Profile with spaces · {name}'
    profile.mkdir()
    if runner:
        folder, exe = runner
        for part in (exe, 'SDL3.dll', 'vise_core.dll', 'xinput1_4.dll', 'vise-bundle.json',
                     'profiles/1.0.2.1.json', 'profiles/natives.1.0.2.1.json'):
            (profile / part).parent.mkdir(exist_ok=True)
            shutil.copyfile(folder / part, profile / part)
        (profile / 'plugins').mkdir()
        target = profile / PLUGIN
        arguments = [profile]
        package = Path('vise')
        item = package / PLUGIN
    else:
        mods = profile / 'mods'
        private = mods / '.pengvin'
        private.mkdir(parents=True)
        (private / 'state.toml').write_text('[enabled]\nother = true\n')
        target = mods / 'ifruit-companion'
        arguments = ['--mods', mods]
        package = item = Path('ifruit-companion')

    # Keep test state and other mods outside the managed payload.
    for file in ('saves/story.dat', 'settings.ini', 'mods/other/readme.txt',
                 'mods/.pengvin/data/ifruit-companion/phone.json' if not runner else 'plugins/other.asi'):
        path = profile / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(os.urandom(128))
    baseline = payload(profile)
    old, new = [payload(work / phase / item) for phase in ('old', 'new')]
    if not old or not new or old == new:
        raise ValueError(f'{name} requires two different packaged payloads')

    def step(build, action, expected):
        before = payload(profile) if action == 'status' else None
        script = work / build / package / 'install.py'
        subprocess.run([sys.executable, '-I', script, action, *arguments], check=True, cwd=work,
                       env=dict(os.environ, HOME=str(work), XDG_DATA_HOME=str(work / 'data'),
                                XDG_CONFIG_HOME=str(work / 'config')), timeout=90)
        if action == 'status' and payload(profile) != before:
            raise ValueError(f'{name} changed profile files while inspecting status')
        if payload(target) != expected:
            raise ValueError(f'{name} unexpected payload after {build} {action}')
        if any(digest(profile / key) != sha for key, sha in baseline.items()):
            raise ValueError(f'{name} changed unrelated data during {build} {action}')

    step('new', 'status', None)
    step('old', 'install', old)
    # A repeated install must leave the original build available for rollback.
    for action, expected in [('install', new), ('install', new), ('status', new), ('rollback', old),
                             ('install', new), ('remove', None), ('rollback', new),
                             ('remove', None)]:
        step('new', action, expected)
    print(f'{name} passed upgrade, rollback, reinstall, removal and restore', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path, help='trusted earlier package directory')
    parser.add_argument('current', type=Path, help='trusted current package directory')
    parser.add_argument('--vodka', type=Path, help='input folder with vodka.exe and VISE')
    parser.add_argument('--bogdy', type=Path, help='input folder with victory-amd.exe and VISE')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifruit-packages-') as scratch:
        root = Path(scratch)
        unpack(args.previous, root / 'old')
        unpack(args.current, root / 'new')
        exercise(root, 'PengVIn')
        if args.vodka:
            exercise(root, 'Vodka', (args.vodka, 'vodka.exe'))
        if args.bogdy:
            exercise(root, 'Bogdy', (args.bogdy, 'victory-amd.exe'))
