"""Collect USB clock bounds around one block of Android control measurements."""
import argparse
from pathlib import Path
import re
import subprocess
import time


def sample(adb, path):
    if not re.fullmatch(r'/data/local/tmp/ifruit-clock\.[A-Za-z0-9]{8}/loop', path):
        raise ValueError('Expected a private temporary control clock path')
    rows = []
    with subprocess.Popen([*adb, 'shell', '-T', path], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        try:
            for i in range(9):  # Exclude process startup.
                start = time.monotonic_ns() // 1000
                proc.stdin.write(b'x')
                proc.stdin.flush()
                phone = int(proc.stdout.readline())
                end = time.monotonic_ns() // 1000
                if i:
                    rows.append([start, end, phone])
        finally:
            proc.stdin.close()
    if proc.returncode:
        raise RuntimeError('Clock probe failed')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transport', type=int)
    parser.add_argument('path')
    parser.add_argument('phase', choices=['before', 'after'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    adb = ['adb', '-t', str(args.transport)]
    if args.phase == 'after' and len(args.output.read_text().splitlines()) != 8:
        parser.error('Need one initial set of eight probes')
    observations = sample(adb, args.path)
    with args.output.open('x' if args.phase == 'before' else 'a') as stream:
        for row in observations:
            print(*row, file=stream)
