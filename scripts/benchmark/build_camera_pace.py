"""Build a Linux-only test relay for timed TCP camera streams with kernel pacing."""
import argparse
import platform
from pathlib import Path

from camera_overlay import overlay_build


def build(binary):
    if platform.machine() != "x86_64":
        raise SystemExit("This socket experiment needs Linux x86-64")
    edits = [
        ('camera_flow.go', 'type cameraFlow struct {',
                           'type cameraFlow struct {\n restoreLimits func()'),
        ('relay.go', '_ = tcp.SetWriteBuffer(48 << 10)',
                     '_ = tcp.SetWriteBuffer(48 << 10)\n'
                     'if flow != nil && c.secure { flow.testPace(tcp) }'),
        ('camera_flow.go', 'func (f *cameraFlow) report() {',
                               'func (f *cameraFlow) report() {\n'
                               'if f.restoreLimits != nil { f.restoreLimits() }'),
    ]
    overlay_build(binary, edits, 'camera_pace')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    build(parser.parse_args().binary)
