"""Build a benchmark relay that shares the delivery budget of congested viewers."""
import argparse
from pathlib import Path

from camera_overlay import overlay_build


def build(binary, *, switch=False):
    # Only test relays can switch modes between subscriptions. Without
    # --switch this reproduces the original always-enabled test binary.
    selection = "liveBudgetSelected()" if switch else "true"
    edits = [('relay.go', 'flow.attachBudget(&s.cameraPool, c.secure)',
              'if flow != nil && c.secure && flow.adaptive && ' + selection +
              ' { flow.pool = &s.cameraPool }')]
    overlay_build(binary, edits, 'camera_share')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('--switch', action='store_true',
                        help='Read BENCH_TMPFS/viewer-budget once per timed HTTPS stream')
    args = parser.parse_args()
    build(args.binary, switch=args.switch)
