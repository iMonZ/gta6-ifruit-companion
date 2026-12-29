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
