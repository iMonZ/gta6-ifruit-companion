"""Build a Linux-only test relay for timed IPv4 camera connections."""
import argparse
from pathlib import Path

from camera_overlay import overlay_build


def build(binary):
    edits = [
        ('camera_flow.go', 'type cameraFlow struct {',
                           'type cameraFlow struct {\n restoreClass func()'),
        ('relay.go', '_ = tcp.SetWriteBuffer(48 << 10)',
                     '_ = tcp.SetWriteBuffer(48 << 10)\n'
                     'if flow != nil && c.secure { flow.testClass(tcp) }'),
        ('camera_flow.go', 'func (f *cameraFlow) report() {',
                               'func (f *cameraFlow) report() {\n'
                               'if f.restoreClass != nil { f.restoreClass() }'),
    ]
    overlay_build(binary, edits, 'camera_class')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    build(parser.parse_args().binary)
