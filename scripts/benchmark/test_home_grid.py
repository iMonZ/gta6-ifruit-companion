"""Check the guarded probe on synthetic local frames without touching a game."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("magick") and shutil.which("node"), "requires ImageMagick and Node")
class HomeGridTests(unittest.TestCase):
    def test_changed_page_with_same_portrait_route(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name, color in (("home", "navy"), ("thread", "white")):
                subprocess.run(["magick", "-size", "512x1024", "xc:" + color,
                                str(folder / (name + ".jpg"))], check=True)
            # The route token stays the same while the menu changes. The last
            # complete JPEG before the tap must override the first one.
            (folder / "fake.cjs").write_text(r"""
const fs = require('node:fs');
let stream;
global.fetch = async () => ({ok:true, body:new ReadableStream({start(c) { stream=c; }})});
function photo(name) {
    const bytes = fs.readFileSync(__dirname+'/'+name+'.jpg');
    const jpeg = Buffer.concat([Buffer.from([255,216,255,239,0,16]),
        Buffer.from('IFRT1:00000002'), bytes.subarray(2)]);
    stream.enqueue(Buffer.concat([Buffer.from('Content-Length: '+jpeg.length+'\r\n\r\n'),
        jpeg, Buffer.from('\r\n')]));
}
global.WebSocket = class {
    constructor() { setImmediate(()=>this.status('hidden', 1)); }
    status(mode, route_id) {
        this.onmessage({data:JSON.stringify({mode,route_id,game_hooked:true,viewer:true,
            frame_routes:true,scoped_input:true,touch:true,phone_visible:mode==='phone'})});
    }
    send(raw) {
        const msg = JSON.parse(raw);
        fs.appendFileSync(__dirname+'/sent',msg.t+'\n');
        if (msg.t === 'unlock') {
            this.status('phone', 2);
            photo('home');
            setTimeout(()=>photo('thread'), 10);
        } else { process.exit(42); }
    }
};
""")
            result = subprocess.run([
                "node", "--require", str(folder / "fake.cjs"), str(HERE / "control_host.cjs"),
                "--disposable", "127.0.0.1:8768", "1", "--after-ready-ms", "100",
                "--home-jpeg", str(folder / "home.jpg"),
            ], input='{"token":"test","pin":"test"}', capture_output=True, text=True, timeout=12)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual((folder / "sent").read_text(), "unlock\n")
            skip = json.loads(result.stderr.splitlines()[0])
            self.assertTrue(skip["skipped"])
            self.assertGreater(skip["difference"], 0.075)
            self.assertNotIn("at", skip)

    def test_camera_repeat_stays_on_the_first_route(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            home = folder / "home.jpg"
            subprocess.run(["magick", "-size", "512x1024", "xc:navy", str(home)], check=True)
            fake = folder / "fake.cjs"
            fake.write_text(r"""
const fs = require('node:fs');
let stream, dispatched = 0;
global.fetch = async url => url.endsWith('/api/status')
    ? {ok:true, json:async () => ({back_presses:12 + dispatched})}
    : {ok:true, body:new ReadableStream({start(c) { stream = c; }})};
const home = fs.readFileSync(__dirname+'/home.jpg');
global.WebSocket = class {
    constructor() { setImmediate(() => this.show('hidden', 1)); }
    show(mode, route_id) {
        const camera = mode === 'camera';
        this.onmessage({data:JSON.stringify({mode,route_id,camera,game_hooked:true,viewer:true,
            frame_routes:true,scoped_input:true,touch:true,phone_visible:mode!=='hidden'})});
        if (mode==='hidden') return;
        const jpeg = Buffer.concat([Buffer.from([255,216,255,239,0,16]),
            Buffer.from('IFRT1:0000000'+route_id),
            camera ? Buffer.from('\xff\xef\x00\x14IFTS1:000000000000','latin1') : Buffer.alloc(0),
            home.subarray(2)]);
        stream.enqueue(Buffer.concat([Buffer.from('Content-Length: '+jpeg.length+'\r\n\r\n'),
            jpeg, Buffer.from('\r\n')]));
    }
    send(raw) {
        const msg = JSON.parse(raw);
        if (msg.t === 'unlock') this.show('phone', 2);
        else if (msg.t === 'touch' && !msg.down) this.show('camera', 3);
        else if (msg.t === 'camera') {
            if (msg.route_id !== 3 || msg.action !== 'exit') process.exit(42);
            if (++dispatched === 1) setImmediate(() => this.show('phone', 4));
        }
    }
    close() { stream.close(); }
};
""")
            for gap, count in [(0, 2), (120, 1)]:
                with self.subTest(gap=gap):
                    result = subprocess.run([
                        "node", "--require", str(fake), str(HERE / "control_host.cjs"),
                        "--disposable", "127.0.0.1:8768", "1", "--after-ready-ms", "0",
                        "--home-jpeg", str(home), "--repeat-exit-ms", str(gap),
                    ], input='{"token":"test","pin":"test"}', capture_output=True, text=True, timeout=12)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    _, exit_row = map(json.loads, result.stdout.splitlines())
                    self.assertEqual(exit_row["backs"], count)
                    self.assertEqual("repeatUs" in exit_row, count == 2)
