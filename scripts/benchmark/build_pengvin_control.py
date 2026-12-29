"""Prepare a private x86-64 Linux control probe. Do not install it in a live profile."""
import argparse
from pathlib import Path
import shutil

from build_vodka_control import ROOT, inject
from build_camera_lock import replace

MOD = ROOT / 'pengvin/ifruit-companion'


def prepare(dest):
    dest.mkdir(mode=0o700)
    for name in ['Cargo.toml', 'Cargo.lock', 'build.rs']:
        shutil.copyfile(MOD / name, dest / name)
    for name in ['src', 'third_party', 'native']:
        shutil.copytree(MOD / name, dest / name, ignore=shutil.ignore_patterns('target', '__pycache__'))
    lib = dest / 'src/lib.rs'
    server = dest / 'src/server.rs'
    shutil.copyfile(Path(__file__).with_name('pengvin_control.rs.in'), dest / 'src/bench.rs')
    inject(lib, 'mod camera;', '\nmod bench;')
    inject(lib, 'fn init(host: Host) -> Result<Self, String> {',
           '\n        bench::start().map_err(|e| e.to_string())?;')
    inject(server, 'let vk = parse_camera_key_action(action, vk)',
           'if action == "exit" { crate::bench::point(1, route_id.unwrap_or(0), 0); }\n    ', True)
    inject(server, '    // Never send an old camera Exit through the general menu Back handler.',
           '\n    if action == "exit" { crate::bench::point(2, pending.route(), hold_ms as u32); }')
    inject(lib, 'fn tick(&self, _: u32, _: f64, player_ready: bool) {',
           '\n        bench::point(3, self.capture.latest.route.load(Ordering::Acquire), 0);')
    replace(lib, 'self.host.input_ext().inject_key(key, down)',
           '''{
                        let accepted = self.host.input_ext().inject_key(key, down);
                        if key == 0x1b {
                            bench::point(if down { 4 } else { 5 },
                                self.capture.latest.route.load(Ordering::Acquire), accepted.into());
                        }
                        accepted
                    }''')
    inject(server, 'self.camera_active.store(active, Ordering::Release);',
           '\n        crate::bench::point(6, pending.route(), active.into());')
    inject(lib, '*watch = mirror::phone(self.host, &self.capture, target_every_ms).map(',
           'bench::point(7, self.capture.latest.route.load(Ordering::Acquire), target_every_ms);\n                ', True)
    inject(lib, '            slots.phone_route = self.route.load(Ordering::Acquire);',
           '\n            bench::point(8, slots.phone_route, 0);')
    inject(lib, 'let Some(bytes) = self.compress(',
           'bench::point(9, route, 0);\n        ', True)
    inject(server, 'self.published_route.store(route, Ordering::Release);',
           '\n            crate::bench::point(10, route, 0);')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path)
    prepare(parser.parse_args().dest)
