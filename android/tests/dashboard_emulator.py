"""Run the dashboard against synthetic vehicle status through a real disposable relay and AVD."""
import re
import threading
import time
import urllib.parse

import emulator
from emulator import APP, adb, capture, push_json, shell, tap, views, wait_for
from handset_emulator import ids


def exercise(f, port, code, local, apk):
    shell('settings put secure immersive_mode_confirmations confirmed')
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

    data = dict(vehicle=True, distance=1550, bearing=45, ground_mps=20, remaining_ms=3000)
    stop = threading.Event()

    def send():
        while not stop.wait(.45):
            try:
                push_json(f, dict(t='status', ok=True, game_hooked=True, phone_visible=False,
                                  viewer=False, ws=True, batch_input=True, standby_notices=True,
                                  drive=data))
            except OSError:
                pass  # Configuration changes can replace the reader.

    def panel(contains, name):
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
        print(name, description, (x, y, r, b), flush=True)

    worker = threading.Thread(target=send, daemon=True)
    worker.start()
    try:
        panel('Estimated 72 kilometres per hour. Direct to waypoint, Ahead right, 1.6 km', 'cover')
        data = dict(vehicle=True, distance=560, bearing=168, ground_mps=11, vehicle_mps=20,
                    road_m=1718, turn='right', turn_m=494, remaining_ms=3000)
        panel('72 kilometres per hour. Turn right in 494 m · 1.7 km remaining', 'route-cover')
        tap(views()['driveInfo'])
        panel('45 miles per hour. Turn right in 0.31 mi · 1.07 mi remaining', 'miles')
        shell('wm size 1968x2184')
        panel('Turn right in 0.31 mi · 1.07 mi remaining', 'inner')
        tap(views()['driveInfo'])
        data = dict(vehicle=True, distance=1210, bearing=-31, vehicle_mps=0,
                    road_m=1840, turn='left', turn_m=343, remaining_ms=3000)
        panel('Turn left in 343 m · 1.8 km remaining', 'route-changed')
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
    emulator.main(exercise)
