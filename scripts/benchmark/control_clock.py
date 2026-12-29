"""Compare first desktop route receipt with Android draw on a bounded clock offset."""
import argparse
import json
from pathlib import Path

from control_response import analyze, summary, write


def bounds(probes):
    """Estimate Android minus desktop microseconds without assuming a symmetric trip."""
    if (len(probes) != 16 or any(b <= a for a, b, _ in probes)
            or any(x[1] > y[0] or x[2] >= y[2] for x, y in zip(probes, probes[1:]))):
        raise ValueError('Need eight ordered USB probes before and after a block')
    # Take the shortest round trip on each side. Keep both feasible intervals,
    # plus 1 ms on either side for drift within this short, awake block.
    edges = [min(group, key=lambda r: r[1] - r[0]) for group in (probes[:8], probes[8:])]
    low = min(u - b for a, b, u in edges) - 1000
    high = max(u - a for a, b, u in edges) + 1000
    if high - low > 10000:
        raise ValueError('Uncertain offset or clock discontinuity')
    return low, high


def compare(data):
    rows = []
    for game, blocks in data.items():
        # Validate the complete session too, including reused IDs between blocks.
        combined = [tap for block in blocks for tap in block['taps']]
        analyze({game: combined})
        previous = prior_arrival = None
        index = 0
        for number, block in enumerate(blocks, 1):
            probes = block['clocks']
            low, high = bounds(probes)
            if previous and (previous[1] > probes[0][0] or previous[2] >= probes[0][2]):
                raise ValueError('Overlapping blocks')
            previous = probes[-1]
            midpoint = (low + high) / 2
            # Event timestamps are integer milliseconds, unlike the USB samples.
            uncertainty = (high - low) / 2 + 1000
            taps = block['taps']
            timings = analyze({game: taps})
            arrivals = block['arrivals']
            if len(arrivals) != len(taps):
                raise ValueError('Missing desktop receipts')
            for tap, timing, (route, arrival) in zip(taps, timings, arrivals):
                if (tap.get('camera_only') or route != tap['after'] or 'observer' not in tap
                        or not probes[7][1] <= arrival <= probes[8][0]):
                    raise ValueError('Missing or mismatched route observation')
                events = {k: (t, d) for k, t, _, d in tap['events']}
                start = events['down'][1] * 1000
                end = (tap.get('stowed') or tap.get('following_status') or tap['events'][-1])[1] * 1000
                if not probes[7][2] <= start <= end < probes[8][2]:
                    raise ValueError('Tap outside synchronized interval')
                local = arrival + midpoint - start
                if local < -uncertainty or (prior_arrival is not None and arrival <= prior_arrival):
                    raise ValueError('Desktop receipt precedes its tap or earlier response')
                prior_arrival = arrival
                index += 1
                timing.update(tap=index, block=number, route=route,
                              local_ms=local / 1000, error_ms=uncertainty / 1000,
                              draw_minus_local_ms=(timing['draw'] * 1000 - local) / 1000)
                rows.append(timing)
    if not rows:
        raise ValueError('No control observations')
    return rows


def aggregate(rows):
    # The normal report groups by window and action. Exclude route and block
    # identifiers from the numeric fields before computing percentiles.
    metrics = [{k: v for k, v in row.items() if k not in ('route', 'block')}
               for row in rows]
    return [{k: round(v, 5) if isinstance(v, float) else v for k, v in result.items()}
            for result in summary(metrics)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('events', type=Path)
    parser.add_argument('summary', type=Path)
    args = parser.parse_args()
    observations = compare(json.loads(args.archive.read_text()))
    write(args.events, observations)
    write(args.summary, aggregate(observations))
