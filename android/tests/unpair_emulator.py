"""Check retry and local removal through a disposable Android 16 device and native relay."""
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET

import emulator
from emulator import APP, adb, shell, tap, views, wait_for


def confirm(key):
    # Allow both the default and large-font forms to scroll.
    for _ in range(4):
        ui = views()
        if key in ui:
            tap(ui[key])
            break
        shell('input swipe 550 2080 550 520 380')
    else:
        raise AssertionError('Missing ' + key)
    time.sleep(.4)
    xml = adb('exec-out', 'uiautomator', 'dump', '/dev/tty').decode()
    root = ET.fromstring(xml[xml.index('<?xml'):xml.rindex('>')+1])
    button, = [e for e in root.iter('node') if e.get('resource-id') == 'android:id/button1'
               and e.get('package') == APP]
    tap(button)


def exercise(f, port, code, local, apk):
    shell('settings put secure immersive_mode_confirmations confirmed')
    shell('wm size 1080x2520')
    shell('wm dismiss-keyguard')
    adb('install', '--no-incremental', '-r', apk)
    adb('reverse', 'tcp:' + port, 'tcp:' + port)
    address = 'http://127.0.0.1:' + port
    link = 'ifruit://pair?host=' + urllib.parse.quote(address, safe='') + '&code=' + code
    shell('am', 'start', '-W', '-a', 'android.intent.action.VIEW',
          '-c', 'android.intent.category.BROWSABLE', '-d', "'" + link + "'")
    wait_for(lambda: 'connectBtn' in views())
    tap(views()['connectBtn'])

    def setup():
        wait_for(lambda: len(f.polls) >= 3, timeout=18)
        f.visible = False
        wait_for(lambda: 'standbySetup' in views(), timeout=15)
        tap(views()['standbySetup'])

    def restart():
        shell('am force-stop ' + APP)
        f.polls.clear()
        f.visible = True
        shell('am start -W -n ' + APP + '/.MainActivity')

    # A different phone can rotate access while this one still has a frame.
    # Reject the status channel independently so a late picture cannot restore access.
    for rejection in (401, 403):
        wait_for(lambda: 'handle' in views(), timeout=18)
        f.reject_status = rejection
        wait_for(lambda: 'standbySetup' in views(), timeout=9)
        ui = views()
        assert 'Pairing rejected' in ui['status'].get('text'), ui['status'].get('text')
        polls = len(f.polls)
        time.sleep(2.4)
        assert len(f.polls) == polls and 'Pairing rejected' in views()['status'].get('text')
        f.reject_status = 0
        tap(views()['status'])
        wait_for(lambda: 'handle' in views(), timeout=15)
        print('Rejected status retired live video and allowed manual retry', rejection, flush=True)

    setup()
    # A normal status object has ok=true but cannot acknowledge rotation.
    confirm('btnUnpair')
    wait_for(lambda: any(path == '/api/unpair' for path, _ in f.events))
    message = views()['setupMsg'].get('text')
    assert 'could not confirm' in message.lower(), message
    restart()
    setup()
    assert not f.bad_auth
    print('Authentication retained across unconfirmed rotation and restart', flush=True)
    confirm('btnForget')
    assert 'forgot' in views()['setupMsg'].get('text').lower()
    restart()
    wait_for(lambda: 'connectBtn' in views())
    assert not f.polls and sum(path == '/api/unpair' for path, _ in f.events) == 1
    print('Forgetting a phone clears saved access without repeating the PC request', flush=True)


if __name__ == '__main__':
    emulator.main(exercise)
