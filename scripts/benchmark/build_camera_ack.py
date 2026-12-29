"""Build a Linux test relay that coalesces JPEGs while TCP is backed up."""
import argparse
from pathlib import Path

from camera_overlay import overlay_build


def build(binary):
    edits = [
        ('camera_flow.go', 'type cameraFlow struct {',
                           'type cameraFlow struct {\n outstanding func() int'),
        ('stream.go', 's.current = part.part', 's.current = s.fresher(part).part'),
        ('relay.go', '_ = tcp.SetWriteBuffer(48 << 10)',
                     '_ = tcp.SetWriteBuffer(48 << 10)\n'
                     'if flow != nil && flow.adaptive && c.secure {\n'
                     '    flow.outstanding = outstandingCamera(tcp)\n}'),
    ]
    overlay_build(binary, edits, 'camera_ack')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    build(parser.parse_args().binary)
