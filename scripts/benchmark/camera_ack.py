"""Recalculate socket and decoder statistics for the Linux camera queue experiment."""
import argparse
import csv
import gzip
from itertools import pairwise
import json
import sys

from camera_age import measure
from camera_tcp import delivery


def cadence(pts):
    """Inspect shorter holds too. A 250 ms cutoff hides uneven shorter intervals."""
    gaps = [b - a for a, b in pairwise(pts)]
    if not gaps or pts[0] != 0 or min(gaps) <= 0:
        raise ValueError('Invalid movie timestamps')
    excess = {f'excess{ms}_ms': sum(max(0, gap - ms * 1000) for gap in gaps) / 1000
              for ms in (50, 80, 100, 150, 200, 250)}
    return dict(frames=len(pts), over250=sum(gap > 250_000 for gap in gaps),
                max_ms=round(max(gaps) / 1000, 2), **excess)


def observations(traces):
    for trace in traces:
        stop = trace['stop']
        label = {k: trace[k] for k in ('trial', 'policy', 'device')}
        age = measure(trace['handoffs'], trace['clocks'], 0, stop)
        socket = delivery(trace['sockets'], 'camera', 0, stop)
        yield dict(label, **age, **socket, **cadence(trace['pts']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', help='Compressed JSON array with a separate trace for each clip')
    args = parser.parse_args()
    with gzip.open(args.trace, 'rt') as stream:
        rows = list(observations(json.load(stream)))
    if not rows:
        parser.error('No clips in input')
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
