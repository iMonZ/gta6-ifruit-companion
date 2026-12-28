"""Run the dashboard against synthetic vehicle status through a real disposable relay and AVD."""
import argparse
import re
import threading
import time
import urllib.parse

import emulator
from emulator import APP, adb, capture, push_json, shell, tap, views, wait_for
from handset_emulator import ids


def posture(opened):
    # The Android 36 default image reports the new hinge state while often
    # retaining its full virtual framebuffer. Set the two windows separately.
    command = 'unfold' if opened else 'fold'
    assert b'OK' in adb('emu', command)
    state = 'OPENED' if opened else 'CLOSED'
    match = re.search(r"identifier=(\d+), name='" + state + "'", shell("cmd device_state print-states"))
    assert match, 'Missing foldable AVD state ' + state
    wait_for(lambda: shell('cmd device_state print-state') == match[1])
    shell('wm size ' + ('1968x2184' if opened else '1080x2520'))


def exercise(f, port, code, local, apk, *, fold=False):
    shell('settings put secure immersive_mode_confirmations confirmed')
    if fold:
        shell('wm density 420')
        posture(False)
    else:
        shell('wm size 1080x2520')
    shell('wm dismiss-keyguard')
    adb('install', '--no-incremental', '-r', apk)
    adb('reverse', 'tcp:' + port, 'tcp:' + port)
    shell(f'pm grant {APP} android.permission.POST_NOTIFICATIONS')
    link = 'ifruit://pair?host=' + urllib.parse.quote('http://127.0.0.1:' + port, safe='') + '&code=' + code
    shell('am', 'start', '-W', '-a', 'android.intent.action.VIEW',
          '-c', 'android.intent.category.BROWSABLE', '-d', "'" + link + "'")

    def stow():
        wait_for(lambda: len(f.polls) >= 3, timeout=18)
        f.visible = False
        try:
            wait_for(lambda: 'standbySetup' in views(), timeout=15)
        except AssertionError:
            capture('stow-failure')
            print('Stow failed', sorted(views()), [path for path, args in f.events][-8:])
            raise

    wait_for(lambda: 'connectBtn' in views())
    tap(views()['connectBtn'])
    stow()
    tap(views()['standbySetup'])
    tap(views()['chkHandset'])
    assert views()['chkHandset'].get('checked') == 'true'
    f.visible = True
    f.polls.clear()
    tap(views()['connectBtn'])
    wait_for(lambda: '801' in ids() and f.upgrades > 0, timeout=20)
    stow()
    assert 'driveInfo' not in views()

    hooked = True
    data = dict(vehicle=True, distance=1550, bearing=45, ground_mps=20, remaining_ms=3000)
    stop = threading.Event()

    def send():
        while not stop.wait(.45):
            try:
                push_json(f, dict(t='status', ok=True, game_hooked=hooked, phone_visible=False,
                                  viewer=False, ws=True, batch_input=True, standby_notices=True,
                                  drive=data))
            except OSError:
                pass  # Configuration changes can replace the reader.

    def panel(contains, name, expect=None):
        time.sleep(1.4)
        ui = views()
        capture(name)
        assert 'driveInfo' in ui and 'standbySetup' in ui, sorted(ui)
        description = ui['driveInfo'].get('content-desc', '')
        assert contains in description, description
        def bounds(node):
            return list(map(int, re.findall(r'\d+', ui[node].get('bounds'))))

        x, y, r, b = bounds('driveInfo')
        assert x > 0 and y >= 0 and r > x and b > y and b <= bounds('standbySetup')[1]
        assert '804' in ids()
        assert ui['driveInfo'].get('clickable') == 'true'
        if expect:
            assert bounds('standby')[2:] == list(expect), bounds('standby')
            assert shell('pidof ' + APP) == pid, 'process restarted on display change'
            # Inspect the pixels too. Accessibility can report text hidden by clipping.
            crop = emulator.screenshot().crop((x, y, r, b)).convert('L')
            width, height = crop.size
            def bright(start, end):
                return crop.crop((int(width*start), 10, int(width*end), height-10)).getextrema()[1]
            assert bright(.06, .30) > 160 and bright(.72, .94) > 160, 'missing speed or guidance'
            if expect[0] == 1968:
                assert bright(.475, .525) < 128, 'instrument drawn over the middle of the display'
                assert bright(.56, .66) > 160, 'missing direction icon'
            else:
                assert bright(.36, .46) > 160, 'missing cover icon'
            for control in ('standbyMessages', 'standbyGallery', 'standbySetup', 'standbyShare'):
                l, top, right, bottom = bounds(control)
                assert 0 <= l < right <= expect[0] and b < top < bottom <= expect[1], (control, bounds(control))

        print(name, description, (x, y, r, b), flush=True)

    pid = shell('pidof ' + APP)
    worker = threading.Thread(target=send, daemon=True)
    worker.start()
    try:
        panel('Estimated 72 kilometres per hour. Direct to waypoint, Ahead right, 1.6 km', 'cover')
        # Losing phone controls on the move must not hide a fresh vehicle fix.
        hooked = False
        data = dict(vehicle=True, distance=129, bearing=30, vehicle_mps=19.312,
                    road_m=426, turn='right', turn_m=109, remaining_ms=2700)
        panel('70 kilometres per hour. Turn right in 109 m · 426 m remaining', 'moving')
        data = dict(vehicle=True, vehicle_mps=19.312)
        wait_for(lambda: '804' not in ids())
        assert 'driveInfo' not in views()
        hooked = True
        data = dict(vehicle=True, distance=560, bearing=168, ground_mps=11, vehicle_mps=20,
                    road_m=1718, turn='right', turn_m=494, remaining_ms=3000)
        panel('72 kilometres per hour. Turn right in 494 m · 1.7 km remaining', 'route-cover')
        tap(views()['driveInfo'])
        panel('45 miles per hour. Turn right in 0.31 mi · 1.07 mi remaining', 'miles')
        if fold:
            before = len(f.events)
            for i, opened in enumerate((True, False, True)):
                posture(opened)
                panel('45 miles per hour. Turn right in 0.31 mi · 1.07 mi remaining',
                      'open-' + str(i) if opened else 'closed-' + str(i),
                      (1968, 2184) if opened else (1080, 2520))
            assert all(path not in ('/api/touch', '/api/input', '/api/unlock') for path, _ in f.events[before:])
        else:
            shell('wm size 1968x2184')
            panel('Turn right in 0.31 mi · 1.07 mi remaining', 'inner')
        tap(views()['driveInfo'])
        data = dict(vehicle=True, distance=1210, bearing=-31, vehicle_mps=0,
                    road_m=1840, turn='left', turn_m=343, remaining_ms=3000)
        panel('Turn left in 343 m · 1.8 km remaining', 'route-changed')
        if fold:
            posture(False)
            data = dict(vehicle=True, distance=920, bearing=151, vehicle_mps=31,
                        road_m=1410, turn='keep_right', turn_m=135, remaining_ms=3000)
            panel('Keep right in 135 m · 1.4 km remaining', 'keep-right', (1080, 2520))
            shell('wm density 480')
            data = dict(vehicle=True, distance=780, bearing=-92, vehicle_mps=17,
                        road_m=1230, turn='u_turn', turn_m=48, remaining_ms=3000)
            panel('U-turn in 48 m · 1.2 km remaining', 'u-turn', (1080, 2520))
            shell('wm density 420')
        data = dict(vehicle=True, distance=1210, bearing=-31, road_m=1840,
                    turn='keep_left', turn_m=5300, remaining_ms=3000)
        panel('Follow route · 1.8 km remaining', 'no-turn')
        data = dict(vehicle=True, distance=256, bearing=-90, ground_mps=5, remaining_ms=3000)
        panel('Left, 256 m', 'rerouted')
        data = dict(vehicle=False)
        wait_for(lambda: '804' not in ids())
        assert 'driveInfo' not in views()
        data = dict(vehicle=True, distance=120, bearing=180, ground_mps=10, remaining_ms=0)
        time.sleep(1)
        assert '804' not in ids() and 'driveInfo' not in views()
        data = dict(vehicle=True, distance=120, bearing=180, ground_mps=10, remaining_ms=3000)
        panel('Behind, 120 m', 'reentered')
        shell('wm size 2184x1080')
        data = dict(vehicle=True, distance=20, bearing=45, ground_mps=0)
        panel('At waypoint', 'landscape')
        data = dict(vehicle=True)
        panel('Speed unavailable. Set a waypoint', 'legacy')
    finally:
        stop.set()
        worker.join(2)
    wait_for(lambda: '804' not in ids())
    assert 'driveInfo' not in views(), 'stale guidance remained'
    print('Expired driving data cleared on standby and in notifications', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fold', action='store_true', help='exercise the disposable foldable AVD')
    args = parser.parse_args()
    if args.fold:
        emulator.main(lambda *params: exercise(*params, fold=True), profile='pixel_9_pro_fold')
    else:
        emulator.main(exercise)
