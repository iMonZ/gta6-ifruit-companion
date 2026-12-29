"""Camera Pro PC copy through the pinned relay on a disposable Android emulator."""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request

import emulator
from camera_emulator import check_details, check_player, check_timing, choose, decode, dialog, picture, recording, require_avd, saved
from emulator import adb, shell, tap, views, wait_for


def compare_versions(original, copy, stamps, recovered):
    require_avd()
    wait_for(lambda: views()['camReview'].get('enabled') == 'true')
    tap(views()['camReview'])
    text = dialog()
    assert 'Compare recordings' in text and 'Play phone recording' in text and 'Play PC copy' in text
    emulator.capture('versions')
    for title, samples in [('Phone recording', stamps), ('PC copy', recovered)]:
        check_timing(text, samples)
        choose('play ' + title.lower())
        wait_for(lambda: 'replay' in dialog().lower(), 20)
        assert title in dialog()
        check_player(samples)
        emulator.capture('played-' + title.split()[0])
        choose('details')
        details = dialog()
        check_details(details, samples)
        choose('done')
        choose('close')
        wait_for(lambda: 'Compare recordings' in dialog())
    choose('done')
    assert {original, copy} <= saved()
    print('Compared both saved tracks, played both versions and checked their own details')


def large_text_versions():
    require_avd()
    previous = shell('settings get system font_scale')
    try:
        shell('settings put system font_scale 2.0')
        time.sleep(2)
        wait_for(lambda: 'camReview' in views(), 15)
        tap(views()['camReview'])
        scale = int(re.findall(r'density: (\d+)', shell('wm density'))[-1]) / 160
        for button, title in [('playPhone', 'Play phone recording'), ('playCopy', 'Play PC copy')]:
            for _ in range(5):
                node = views().get(button)
                if node is not None:
                    x, y, right, bottom = map(int, re.findall(r'\d+', node.get('bounds')))
                    if bottom - y >= round(48 * scale):
                        break
                shell('input swipe 540 1590 540 1010 420')
            else:
                raise AssertionError(button)
            assert node.get('text') == title and node.get('enabled') == 'true'
            emulator.capture('large-' + button)
        choose('done')
        print('Both comparison buttons accessible with 200% text')
    finally:
        if previous == 'null':
            shell('settings delete system font_scale')
        else:
            shell('settings put system font_scale ' + str(float(previous)))
        time.sleep(2)
        wait_for(lambda: 'camRecord' in views(), 15)


def recover_pair(before):
    require_avd()
    wait_for(lambda: len(saved() - before) == 1)
    original, = saved() - before
    digest = shell('sha256sum', original)
    assert views()['camRecord'].get('text') == 'Skip copy'
    # 180 ms per picture on the test relay. Let a playable prefix arrive.
    time.sleep(4)
    shell('am force-stop ' + emulator.APP)
    assert saved() - before == {original}
    shell('am start -W -n ' + emulator.APP + '/.MainActivity')
    wait_for(lambda: 'camRecord' in views(), 15)
    ui = views()
    assert ui['camRecord'].get('text') == 'Recover'
    tap(ui['camRecord'])
    choose('save clip')
    wait_for(lambda: len(saved() - before) == 2)
    copy, = saved() - before - {original}
    assert digest == shell('sha256sum', original)
    stamps, recovered = decode(original, 'original'), decode(copy, 'recovered-copy')
    assert recovered[-1] < stamps[-1]
    assert max(b - a for a, b in zip(stamps, stamps[1:])) > .60
    assert max(b - a for a, b in zip(recovered, recovered[1:])) <= .25
    compare_versions(original, copy, stamps, recovered)

    # Remove only the disposable emulator's just-recovered copy.
    assert re.fullmatch(r'/sdcard/Movies/iFruit/iFruit-[0-9]+[.]mp4', copy)
    shell('rm', copy)
    tap(views()['camReview'])
    choose('play pc copy')
    wait_for(lambda: 'Compare recordings' in dialog())
    choose('play phone recording')
    wait_for(lambda: 'replay' in dialog().lower(), 20)
    choose('close')
    choose('done')
    assert digest == shell('sha256sum', original)
    print('Recovered the correct pair. Deleting the copy left the original playable.')


def exercise(f, port, code, local, apk, *, slow=False, extended=False, hold=None, recover=False, resume=None):
    shell('settings put secure immersive_mode_confirmations confirmed')
    shell('wm dismiss-keyguard')
    adb('install', '--no-incremental', '-r', apk)
    request = urllib.request.Request(local + '/secure-qr', method='POST',
                                     headers={'Origin': local, 'X-iFruit-Setup': '1'})
    with urllib.request.urlopen(request, timeout=5) as res:
        link = subprocess.check_output(['zbarimg', '-q', '--raw', '-'], input=res.read()).decode().strip()
    host, = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)['host']
    assert host.startswith('https://127.0.0.1:')
    endpoint = 'tcp:' + host.rsplit(':', 1)[1]
    adb('reverse', endpoint, endpoint)
    shell('am', 'start', '-W', '-a', 'android.intent.action.VIEW',
          '-c', 'android.intent.category.BROWSABLE', '-d', "'" + link + "'")
    wait_for(lambda: 'connectBtn' in views())
    for _ in range(5):
        ui = views()
        if 'chkSourceCopy' in ui:
            break
        shell('input swipe 500 1770 500 950 400')
    assert ui['chkSourceCopy'].get('checked') == 'false'
    assert 'chkLongCopy' not in ui
    tap(ui['chkSourceCopy'])
    ui = views()
    assert ui['chkSourceCopy'].get('checked') == 'true'
    if 'chkLongCopy' not in ui:
        shell('input swipe 500 1770 500 1350 400')
        ui = views()
    assert ui['chkLongCopy'].get('checked') == 'false'
    if extended:
        tap(ui['chkLongCopy'])
        assert views()['chkLongCopy'].get('checked') == 'true'
    for _ in range(5):
        ui = views()
        if 'connectBtn' in ui:
            break
        shell('input swipe 500 950 500 1770 400')
    frames = [picture(49, i) for i in range(20)]
    f.camera, f.frame_route, f.image = True, 49, frames[0]
    done = threading.Event()

    def animate():
        i = 0
        while not done.wait(.08):
            frame = frames[i % len(frames)]
            stamp = b'\xff\xef\x00\x14IFTS1:%012X' % (i * 80_000)
            f.image = frame[:12] + b'%08X' % f.frame_route + stamp + frame[20:]
            i += 1

    worker = threading.Thread(target=animate, daemon=True)
    worker.start()
    try:
        tap(ui['connectBtn'])
        wait_for(lambda: 'camRecord' in views(), timeout=14)
        button = views()['camRecord']
        before = saved()
        tap(button)
        if recover:
            # The recovered prefix should end before this late source gap.
            # Only the full original should offer a jump after restart.
            time.sleep(6)
            f.paused = True
            try:
                time.sleep(.72)
            finally:
                f.paused = False
            time.sleep(1.28)
        else:
            time.sleep(32 if extended else 4 if slow else 2.5)
        assert recording(button)
        if hold:
            # Withhold an interior interval on the phone only so the two
            # playback buttons must use different gap information.
            hold.touch()
            time.sleep(.72)
            hold.unlink()
            time.sleep(1.2)
            # Also withhold the tail through Stop.
            hold.touch()
            time.sleep(1.2)
        tap(button)
        if recover:
            recover_pair(before)
            return
        if hold:
            hold.unlink()
        if slow:
            # The original has been sealed. Dropping control permission on this
            # same camera route must not discard the already-recorded pictures.
            wait_for(lambda: len(saved() - before) == 1)
            assert views()['camRecord'].get('text') == 'Skip copy'
            f.view_only = True
            try:
                wait_for(lambda: 'camRecord' not in views(), timeout=5)
                time.sleep(.5)
            finally:
                f.view_only = False
            wait_for(lambda: 'camRecord' in views())
            assert views()['camRecord'].get('text') == 'Skip copy' or len(saved() - before) == 2, \
                'Lost the PC copy when live controls were briefly unavailable'
        wait_for(lambda: len(saved() - before) == 2, timeout=60 if extended else 20)
        original, copy = sorted(saved() - before)
        stamps = decode(original, 'original')
        recovered = decode(copy, 'pc-copy')
        assert recovered[-1] >= stamps[-1] * .8
        assert all(abs(t - round(t / .08) * .08) < .001 for t in recovered)
        if resume:
            count = int(resume.read_text())
            skip = int(resume.with_suffix('.skip').read_text())
            assert skip == 7 and len(recovered) == count, (count, skip, len(recovered))
            assert all(abs(b - a - .08) < .001 for a, b in zip(recovered, recovered[1:]))
            print('Resumed after', skip, 'complete pictures and verified all', count, 'timestamps')
            compare_versions(original, copy, stamps, recovered)
        if hold:
            assert max(b - a for a, b in zip(stamps, stamps[1:])) > .60
            assert max(b - a for a, b in zip(recovered, recovered[1:])) <= .25
            assert .8 <= recovered[-1] - stamps[-1] <= 1.6, (stamps[-1], recovered[-1])
        if hold:
            compare_versions(original, copy, stamps, recovered)
            large_text_versions()
        if extended:
            assert recovered[-1] > 30
        assert not f.bad_auth
        if slow:
            before = saved()
            tap(views()['camRecord'])
            time.sleep(3)
            tap(button)
            wait_for(lambda: len(saved() - before) >= 1)
            original, = saved() - before
            digest = shell('sha256sum', original)
            skip = views()['camRecord']
            assert skip.get('text') == 'Skip copy' and skip.get('enabled') == 'true'
            tap(skip)
            wait_for(lambda: views()['camRecord'].get('content-desc') == 'Record silent game video')
            assert saved() - before == {original}
            assert shell('sha256sum', original) == digest
            stamps = decode(original, 'skipped-copy-original')
            tap(views()['camReview'])
            wait_for(lambda: 'replay' in dialog().lower(), 15)
            assert 'Last clip' in dialog()
            choose('details')
            check_timing(dialog(), stamps)
            choose('done')
            choose('close')
            print('Skipping the next copy cleared the old comparison')
            # A real camera change during download invalidates the copy, even
            # if the new page is also a camera with live controls.
            before = saved()
            tap(views()['camRecord'])
            time.sleep(4)
            tap(button)
            wait_for(lambda: len(saved() - before) == 1)
            original, = saved() - before
            digest = shell('sha256sum', original)
            assert views()['camRecord'].get('text') == 'Skip copy'
            f.frame_route = 50
            wait_for(lambda: views().get('camRecord', {}).get('content-desc') == 'Record silent game video')
            assert saved() - before == {original}
            assert shell('sha256sum', original) == digest
            decode(original, 'changed-camera-original')
        # Automatic camera exit closes the recording without a second save.
        before = saved()
        tap(views()['camRecord'])
        time.sleep(1.6)
        f.camera, f.frame_route = False, 51
        wait_for(lambda: len(saved() - before) == 1)
        wait_for(lambda: 'camRecord' not in views())
        path, = saved() - before
        decode(path, 'interrupted-original')
    finally:
        done.set()
        worker.join(2)


def tail_overlay(temp, hold):
    source = emulator.ROOT / 'pengvin/ifruit-companion/native/stream.go'
    text = source.read_text()
    marker = 'flow.capture.observe(part, route)'
    assert text.count(marker) == 1 and text.count('import (') == 1
    text = text.replace('import (', 'import (\n    "os"')
    path = json.dumps(str(hold.resolve()))
    text = text.replace(marker, marker + f'\n if _, err := os.Stat({path}); err == nil {{ continue }}')
    helper = temp / source.name
    helper.write_text(text)
    overlay = temp / 'overlay.json'
    overlay.write_text(json.dumps({'Replace': {str(source): str(helper)}}))
    return overlay


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--long', action='store_true', help='verify a PC copy past the default 30 seconds')
    mode.add_argument('--recover', action='store_true', help='recover an interrupted PC copy and review both files')
    mode.add_argument('--slow', action='store_true', help='delay the test relay to exercise Skip copy')
    mode.add_argument('--resume', action='store_true', help='cut the connection during picture eight')
    mode.add_argument('--tail', action='store_true', help='withhold the last 1.2 seconds of live delivery')
    args = parser.parse_args()
    if args.resume:
        # The real HTTPS relay returns a short body with the original Content-Length.
        # Interrupt a JPEG, not just the boundary between two pictures.
        source = emulator.ROOT / 'pengvin/ifruit-companion/native/camera_copy.go'
        text = source.read_text()
        marker = 'if _, err := w.Write(jpg); err != nil {'
        assert text.count(marker) == 1
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evidence = root / 'resume'
            left, right = text.rsplit('for _, jpg := range frames {', 1)
            text = left + 'for index, jpg := range frames {' + right
            inject = """
            if send.transfer != nil {
                if r.Header.Get(resumeHeader) == "ready" && index == 7 {
                    os.WriteFile(PATH, []byte(strconv.Itoa(len(frames))), 0600)
                    w.Write(jpg[:len(jpg)/2])
                    return
                }
                if r.Header.Get(resumeHeader) != "ready" && index == 0 {
                    os.WriteFile(PATH+".skip", []byte(r.Header.Get(resumeHeader)), 0600)
                }
            }
            """.replace('PATH', json.dumps(str(evidence)))
            helper = root / source.name
            helper.write_text(text.replace('import (', 'import (\n    "os"').replace(marker, inject + marker))
            overlay = root / 'overlay.json'
            overlay.write_text(json.dumps({'Replace': {str(source): str(helper)}}))
            os.environ['GOFLAGS'] = f'-overlay={overlay}'
            emulator.main(lambda *values: exercise(*values, resume=evidence))
    elif args.tail:
        with tempfile.TemporaryDirectory() as tmp:
            hold = Path(tmp) / 'hold'
            os.environ['GOFLAGS'] = f'-overlay={tail_overlay(Path(tmp), hold)}'
            emulator.main(lambda *values: exercise(*values, hold=hold))
    elif not (args.slow or args.recover):
        emulator.main(lambda *values: exercise(*values, extended=args.long))
    else:
        # Apply only to the disposable test helper. Leave the signed app unchanged.
        source = emulator.ROOT / 'pengvin/ifruit-companion/native/camera_copy.go'
        text = source.read_text()
        loop = 'for _, jpg := range frames {'
        assert text.count(loop) == 2
        with tempfile.TemporaryDirectory() as tmp:
            overlay, helper = Path(tmp) / 'overlay.json', Path(tmp) / source.name
            left, right = text.rsplit(loop, 1)
            helper.write_text(left + loop + '\n time.Sleep(180 * time.Millisecond)\n' + right)
            overlay.write_text(json.dumps({'Replace': {str(source): str(helper)}}))
            os.environ['GOFLAGS'] = f'-overlay={overlay}'
            emulator.main(lambda *values: exercise(*values, slow=True, recover=args.recover))
