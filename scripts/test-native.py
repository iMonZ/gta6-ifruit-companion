"""Exercise the Linux helper's first-run and ownership contract without opening a browser."""
from contextlib import ExitStack
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'pengvin/ifruit-companion/native'


class Game(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/api/status' or self.headers.get('Authorization') != 'Bearer fixture-0123456789:0123':
            self.send_error(401)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{}')

    def log_message(self, *args):
        pass


def run():
    with tempfile.TemporaryDirectory() as tmp, HTTPServer(('127.0.0.1', 0), Game) as game, ExitStack() as stack:
        # Android can poll the game while the browser fixture requests status.
        worker = threading.Thread(target=game.serve_forever, args=(.05,), daemon=True)
        worker.start()
        stack.callback(worker.join)
        stack.callback(game.shutdown)
        folder = Path(tmp)
        config = folder / 'companion.json'
        config.write_text('{"token":"fixture-0123456789","pin":"0123"}')
        helper = folder / 'relay'
        subprocess.run(['go', 'build', '-mod=readonly', '-o', helper, '.'], cwd=NATIVE, check=True)
        launcher = folder / 'xdg-open'
        launcher.write_text('#!/bin/sh\nprintf "%s" "$1" > "$OUTPUT"\n')
        launcher.chmod(0o700)
        output = folder / 'url'
        env = dict(os.environ, PATH=tmp, OUTPUT=str(output), IFRUIT_NO_BROWSER='0')
        http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        # Use the same phone port across launches to exercise the saved endpoint.
        port = '0'
        mobile = None
        # Endpoint, whether setup should open, whether to record a new pairing.
        for endpoint, expected, pair in (
                ('default', True, True), ('default', False, False),
                ('custom', True, True), ('custom', False, False),
                ('default', True, True), ('rotated', True, False),
                ('invalid', True, False)):
            env.pop('IFRUIT_ANDROID_PORT', None)
            if endpoint == 'custom' and mobile is None:
                # Change only Android. The existing pairing marker must not hide setup.
                mobile = int(port)
                while mobile in (int(port), int(port) + 1000):
                    with socket.socket() as probe:
                        probe.bind(('127.0.0.1', 0))
                        mobile = probe.getsockname()[1]
            if endpoint == 'custom':
                env['IFRUIT_ANDROID_PORT'] = str(mobile)
            elif endpoint == 'invalid':
                env['IFRUIT_ANDROID_PORT'] = port
            elif endpoint == 'rotated':
                config.write_text('{"token":"fixture-0123456789","pin":"4567"}')
            output.unlink(missing_ok=True)
            with subprocess.Popen([helper, '--managed', '--config', config, '--address', '127.0.0.1',
                                   '--desktop-port', '0', '--port', port, '--vodka-port', str(game.server_port)],
                                  stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env) as proc:
                try:
                    line = proc.stderr.readline()
                    desktop, port = re.findall(r'127[.]0[.]0[.]1:([0-9]+)', line)
                    url = 'http://127.0.0.1:' + desktop + '/'
                    with http.open(url, timeout=3) as response:
                        page = response.read()
                        assert b'New pairing code' in page
                        if endpoint == 'custom':
                            assert f'id="android-address">127.0.0.1:{mobile}<'.encode() in page
                            with socket.create_connection(('127.0.0.1', mobile), timeout=2):
                                pass
                        elif endpoint == 'invalid':
                            assert b'id="secure" disabled' in page
                            assert b'Unavailable. Check IFRUIT_ANDROID_PORT' in page
                    deadline = time.monotonic() + (3 if expected else .3)
                    while time.monotonic() < deadline and not (output.exists() and output.stat().st_size):
                        time.sleep(.01)
                    assert (output.read_text() if output.exists() else None) == (url if expected else None)
                    if pair:
                        status = urllib.request.Request(f'http://127.0.0.1:{port}/api/status',
                                                        headers={'Authorization': 'Bearer fixture-0123456789:0123'})
                        with http.open(status, timeout=3) as response:
                            assert response.read() == b'{}'
                        assert Path(str(config) + '.paired').is_file()
                finally:
                    proc.stdin.close()
                    try:
                        assert proc.wait(timeout=4) == 0
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        raise
            addresses = [desktop, port]
            if endpoint == 'custom':
                addresses.append(mobile)
            for address in addresses:
                with socket.socket() as probe:
                    probe.settimeout(1)
                    assert probe.connect_ex(('127.0.0.1', int(address))) != 0, 'orphan listener'
    print('First launch, saved pairing, Android endpoint changes, credential rotation and managed shutdown passed')


if __name__ == '__main__':
    run()
