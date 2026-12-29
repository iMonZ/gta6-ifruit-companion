"""Sample cumulative Linux pressure counters for a private PengVIn title scope."""
import argparse
import csv
from pathlib import Path
import time


def some(path):
    for line in path.read_text().splitlines():
        if line.startswith('some '):
            return int(line.split('total=')[1])
    raise ValueError(f'Missing some pressure counter in {path.name}')


def record(pid, output):
    base = Path('/proc') / str(pid)
    entry = (base / 'cgroup').read_text().strip()
    if not entry.startswith('0::/') or '\n' in entry:
        raise ValueError('Expected unified cgroup v2')
    group = Path('/sys/fs/cgroup') / entry[4:]
    if not group.name.startswith('pengvin-title-') or '..' in group.parts:
        raise ValueError('Expected PengVIn title scope')
    with output.open('x', buffering=1) as stream:
        writer = csv.writer(stream)
        writer.writerow(['start', 'mem', 'io', 'end'])
        while base.exists() and group.exists():
            start = time.monotonic_ns() // 1000
            memory = some(group / 'memory.pressure')
            io = some(group / 'io.pressure')
            writer.writerow([start, memory, io, time.monotonic_ns() // 1000])
            time.sleep(.019)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pid', type=int)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        record(args.pid, args.output)
    except KeyboardInterrupt:
        pass
