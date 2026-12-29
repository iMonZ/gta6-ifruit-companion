"""Build a side-by-side handset test APK and compare it to the pinned app. Never install it."""
import argparse
import contextlib
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

import release

PACKAGE = 'com.gta6.ifruit'
PREVIEW = PACKAGE + '.preview'
PINNED = release.ROOT / release.NATIVE / 'assets' / release.APK


def payload(apk):
    """All uncompressed entries except the separately checked manifest and signing metadata."""
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        release.require(len(set(names)) == len(names), 'Duplicate APK entries')
        release.require({'classes.dex', 'resources.arsc', 'AndroidManifest.xml'} <= set(names),
                        'Missing Android payload')
        return {name: hashlib.sha256(z.read(name)).digest() for name in names
                if name != 'AndroidManifest.xml' and not re.fullmatch(
                    r'META-INF/(MANIFEST\.MF|[^/]+\.(?:SF|RSA|EC|DSA))', name)}


def expected_manifest(original):
    # aapt2 expands relative class names so the renamed app still loads the original classes.
    field = f'package="{PACKAGE}" (Raw: "{PACKAGE}")'
    release.require(original.count(field) == 1, 'Check the pinned manifest package')
    lines = original.replace(field, field.replace(PACKAGE, PREVIEW)).splitlines()
    for index, line in enumerate(lines):
        if 'android:name(' in line and ')=".' in line:
            lines[index] = line.replace('".', '"' + PACKAGE + '.')
    return '\n'.join(lines)


def verify(preview):
    with contextlib.chdir(release.ROOT):
        release.validate_apk(PINNED)
    tools = (Path(os.environ.get('ANDROID_HOME', Path.home() / 'Android/sdk')) /
             'build-tools' / os.getenv('ANDROID_BUILD_TOOLS', '35.0.0'))
    release.run(tools / 'apksigner', 'verify', preview)

    def manifest(apk):
        return release.output(tools / 'aapt2', 'dump', 'xmltree', apk, '--file', 'AndroidManifest.xml')

    release.require(manifest(preview) == expected_manifest(manifest(PINNED)),
                    'Unexpected Android preview manifest')
    release.require(payload(preview) == payload(PINNED), 'Preview code or resources differ from pinned APK')


def build(destination):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        android = release.ROOT / 'android'
        for subdir in ('src', 'res'):
            shutil.copytree(android / subdir, folder / subdir)
        shutil.copyfile(android / 'AndroidManifest.xml', folder / 'AndroidManifest.xml')
        script = (android / 'build.sh').read_text()
        marker = '--manifest AndroidManifest.xml '
        release.require(script.count(marker) == 1, 'Check the Android resource build')
        script = script.replace(marker, marker + '--rename-manifest-package ' + PREVIEW + ' ')
        (folder / 'build.sh').write_text(script)
        env = os.environ.copy()
        env.pop('KEYSTORE', None)
        release.run('bash', 'build.sh', cwd=folder, env=env)
        apk = folder / release.APK
        verify(apk)
        with destination.open('xb') as out:
            out.write(apk.read_bytes())
    print(f'Verified {PREVIEW} at {destination}  {release.digest(destination)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new APK path outside the release bundle')
    args = parser.parse_args()
    if args.destination.exists():
        parser.error('Use a new output file')
    build(args.destination)
