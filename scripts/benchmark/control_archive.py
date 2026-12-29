"""Join per-block control attempts with frame route markers and USB timestamps."""
import argparse
import csv
import itertools
import json
from pathlib import Path

from control_clock import compare


def normalize(event, zero_ms):
    name, t, route, detail = event
    shift = zero_ms if name in ('down', 'up', 'stage', 'draw') else 0
    return [name, int(t) - zero_ms, int(route), int(detail) - shift]


def routes(frames):
    """Keep first receipt and type counts. Never bridge two separate activations."""
    observed = {}
    previous = None
    for route, group in itertools.groupby(frames, key=lambda r: int(r['route'])):
        if route <= 0:
            raise ValueError('Untagged stream')
        if route in observed:
            raise ValueError('Reused observer route')
        first = None
        counts = [0, 0]
        for frame in group:
            stamp = int(frame['arrival_us'])
            if previous is not None and stamp < previous:
                raise ValueError('Desktop stream reordered')
            if first is None:
                first = stamp
            previous = stamp
            counts[int(int(frame['published_us']) == 0)] += 1
        observed[route] = first, counts
    return observed


def session(folder, game, blocks):
    with (folder / 'frames.csv').open() as stream:
        observed = routes(csv.DictReader(stream))
    result = []
    for index in range(1, blocks + 1):
        name = folder / f'{game}{index}'
        probes = [list(map(int, line.split())) for line in name.with_suffix('.clock').read_text().splitlines()]
        if len(probes) != 16:
            raise ValueError('Missing clock samples')
        if index == 1:
            origin = probes[0][0]
            zero_ms = probes[0][2] // 1000
        clocks = [[a - origin, b - origin, u - zero_ms * 1000] for a, b, u in probes]
        taps, arrivals = [], []
        for line in name.with_suffix('.jsonl').read_text().splitlines():
            row = json.loads(line)
            # Never propagate arbitrary fields from a private run.
            tap = dict(action=row['action'], before=int(row['before']), after=int(row['after']),
                       events=[normalize(e, zero_ms) for e in row['events']])
            if 'returned_mode' in row:
                tap['returned_mode'] = row['returned_mode']
            if 'stowed' in row:
                tap['stowed'] = normalize(row['stowed'], zero_ms)
            if (tap.get('returned_mode') == 'phone' and tap['action'] == 'exit'
                    and len(tap['events']) == 7 and tap['events'][-2][0] == 'commit'
                    and tap['events'][-1][0] == 'status'):
                tap['following_status'] = tap['events'].pop()
            route = tap['after']
            if row.get('camera_only') or route not in observed:
                raise ValueError('No tagged desktop response')
            stamp, tap['observer'] = observed[route]
            arrivals.append([route, stamp - origin])
            taps.append(tap)
        result.append(dict(clocks=clocks, arrivals=arrivals, taps=taps))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pg', type=Path)
    parser.add_argument('vod', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--blocks', type=int, default=2)
    args = parser.parse_args()
    data = {game: session(folder, game, args.blocks) for game, folder in [('pg', args.pg), ('vod', args.vod)]}
    compare(data)
    with args.output.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
