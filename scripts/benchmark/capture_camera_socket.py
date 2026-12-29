"""Sample a paired preview's Linux TCP counters or join a private capture offline."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from camera_socket import events, unpack

OPTIONAL = ('cwnd', 'mss', 'snd_wnd', 'unacked', 'delivered', 'dsack')
CORE = ('before', 'arrival_us', 'queue', 'notsent', 'acked', 'retrans')


def sample(text, peer, before, end):
    lines = text.splitlines()
    if len(lines) % 2:
        raise ValueError('Incomplete ss observation')
    for header, info in zip(lines[::2], lines[1::2]):
        address, port = header.split()[-1].rsplit(':', 1)
        if address != peer:
            continue
        counters = dict(re.findall(r'(\w+):(\d+)', info))
        if int(counters.get('bytes_sent', 0)) < 1000000:
            continue
        yield ['camera:' + str(int(port)), before, end, int(header.split()[-3]),
               counters.get('notsent', 0), counters['bytes_acked'], counters.get('bytes_retrans', 0),
               *(counters.get(k, 0) for k in (*OPTIONAL[:-1], 'dsack_dups'))]


def collect(peer, port):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['peer', *CORE, *OPTIONAL])
    while True:
        before = time.monotonic_ns() // 1000
        result = subprocess.check_output(['ss', '-Hnti', f'sport = :{port}'], text=True)
        writer.writerows(sample(result, peer, before, time.monotonic_ns() // 1000))
        sys.stdout.flush()
        time.sleep(.018)


def join(folder, phone, run, start, stop):
    def rows(name):
        return [list(map(int, line.split())) for line in (folder / name).read_text().splitlines()]

    clocks = rows('clock')
    zero = clocks[0][2]
    _, reads, frames = unpack((folder / 'reads').read_bytes(), zero, start)
    queue, _, _ = unpack((folder / 'queue').read_bytes(), zero, start)
    with (folder / 'tcp.csv').open() as f:
        observations = list(csv.DictReader(f))
    if len({r['peer'] for r in observations}) != 1:
        raise ValueError('Expected exactly one camera connection')
    samples = []
    for r in observations:
        fields = CORE + OPTIONAL if 'cwnd' in r else CORE
        values = [int(r[k]) for k in fields]
        values[0] -= start
        values[1] -= start
        samples.append(values)
    local = [b - start for _, b, _ in rows('local')]
    if not local or local[0] >= 0 or local[-1] <= stop - start or any(
            a >= b for a, b in zip(local, local[1:])):
        raise ValueError('Local control must span recording')
    data = dict(phone=phone, run=run, stop=stop - start,
                clocks=[[a - start, b - start, u - zero] for a, b, u in clocks],
                queue=queue, reads=reads, frames=frames, tcp=samples, local=local)
    list(events(data))  # Reject unusable captures before export.
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    observe = commands.add_parser('observe')
    observe.add_argument('address')
    observe.add_argument('--port', type=int, default=53317)
    merge = commands.add_parser('join')
    merge.add_argument('folder', type=Path)
    merge.add_argument('phone', choices=['Fold7', 'REDMAGIC'])
    merge.add_argument('run', type=int)
    merge.add_argument('start', type=int)
    merge.add_argument('stop', type=int)
    args = parser.parse_args()
    if args.action == 'observe':
        collect(args.address, args.port)
    else:
        data = join(args.folder, args.phone, args.run, args.start, args.stop)
        sys.stdout.buffer.write(gzip.compress(json.dumps([data], separators=(',', ':')).encode(), mtime=0))


if __name__ == '__main__':
    main()
