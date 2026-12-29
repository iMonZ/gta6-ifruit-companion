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


CAMERA_FIELDS = ('full', 'iof', 'sys_full', 'resident', 'swap', 'limit', 'high', 'max', 'oom', 'killed')


def pressure(path):
    values = {}
    for line in path.read_text().splitlines():
        kind, *fields = line.split()
        values[kind] = int(dict(field.split('=', 1) for field in fields)['total'])
    return values['some'], values['full']


def camera_sample(group, system=Path('/proc/pressure/memory')):
    # Read the title scope, not the launcher. Global PSI may include unrelated services.
    mem, full = pressure(group / 'memory.pressure')
    io, iof = pressure(group / 'io.pressure')
    _, system_full = pressure(system)
    events = dict(line.split() for line in (group / 'memory.events.local').read_text().splitlines())
    return [mem, io, full, iof, system_full, int((group / 'memory.current').read_text()),
            int((group / 'memory.swap.current').read_text()), (group / 'memory.max').read_text().strip(),
            *(int(events[key]) for key in ('high', 'max', 'oom', 'oom_kill'))]


def record(pid, output, *, camera=False):
    base = Path('/proc') / str(pid)
    entry = (base / 'cgroup').read_text().strip()
    if not entry.startswith('0::/') or '\n' in entry:
        raise ValueError('Expected unified cgroup v2')
    group = Path('/sys/fs/cgroup') / entry[4:]
    if not group.name.startswith('pengvin-title-') or '..' in group.parts:
        raise ValueError('Expected PengVIn title scope')
    with output.open('x', buffering=1) as stream:
        writer = csv.writer(stream)
        writer.writerow(['start', 'mem', 'io', *(CAMERA_FIELDS if camera else ()), 'end'])
        while base.exists() and group.exists():
            start = time.monotonic_ns() // 1000
            try:
                values = camera_sample(group) if camera else [
                    some(group / 'memory.pressure'), some(group / 'io.pressure')]
            except FileNotFoundError:
                if not base.exists() or not group.exists():
                    break
                raise
            writer.writerow([start, *values, time.monotonic_ns() // 1000])
            time.sleep(.019)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pid', type=int)
    parser.add_argument('output', type=Path)
    parser.add_argument('--camera', action='store_true',
                        help='include full pressure, memory use and title limit events')
    args = parser.parse_args()
    try:
        record(args.pid, args.output, camera=args.camera)
    except KeyboardInterrupt:
        pass
