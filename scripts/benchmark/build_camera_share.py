"""Build a benchmark relay that shares the delivery budget of congested viewers."""
import argparse
from pathlib import Path

from camera_overlay import overlay_build


def build(binary):
    edits = [
        ('relay.go', 'type relay struct {', 'type relay struct {\n cameraPool viewerPool'),
        ('relay.go', 'c.flow.Store(flow)',
         'if flow != nil && c.secure && flow.adaptive { flow.pool = &s.cameraPool }\n c.flow.Store(flow)'),
        ('camera_flow.go', 'type cameraFlow struct {',
         'type cameraFlow struct {\n pool *viewerPool\n shared atomic.Int64'),
        ('camera_flow.go', 'block := f.lastBlock.Load()',
         'block := f.lastBlock.Load()\n rate := f.viewerRate(now, route, block)'),
        ('camera_flow.go', 'time.Duration(size)*time.Second/500000',
         'time.Duration(size)*time.Second/rate'),
        ('stream.go', 'defer close(s.done)',
         'defer close(s.done)\n if flow != nil { defer flow.leavePool() }'),
        ('camera_flow.go', 'func (f *cameraFlow) report() {',
         'func (f *cameraFlow) report() {\n if f.trace && f.pool != nil { '
         'log.Printf("camera shared=%d", f.shared.Load()) }'),
    ]
    overlay_build(binary, edits, 'camera_share')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    build(parser.parse_args().binary)
