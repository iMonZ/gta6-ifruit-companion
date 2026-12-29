"""Recheck the paired ordinary and compact camera trials, including both MP4 timelines."""
import argparse
import csv
import gzip
import json
from bisect import bisect_right
from pathlib import Path
import sys

from camera_ack import cadence
from copy_resume import verify


def arrival_pauses(rows):
    """Use only intervals within each clock, never a host-to-phone offset."""
    arrivals = [t for _, t, _ in rows]
    pauses = close = burst = 0
    for i in range(1, len(rows)):
        if arrivals[i] - arrivals[i - 1] <= 250_000:
            continue
        pauses += 1
        close += rows[i][0] - rows[i - 1][0] <= 100_000
        last = bisect_right(arrivals, arrivals[i] + 100_000, lo=i) - 1
        burst += rows[last][0] - rows[i][0] >= 250_000
    return dict(arrival_gaps=pauses, source_within100=close, burst_after_gap=burst)


def compare(traces, clips=None):
    pairs = {}
    for row in traces:
        key = row['runner'], row['phone_model'], row['mode']
        if key in pairs:
            raise ValueError('Duplicate take')
        pairs[key] = row
    expected = [(game, phone, mode) for game in ('PengVIn', 'Vodka')
                for phone in ('Fold7', 'REDMAGIC') for mode in ('base', 'pack')]
    if set(pairs) != set(expected):
        raise ValueError('Need one ordinary and one packed take per game and phone')
    for game, phone, mode in expected:
        row = pairs[game, phone, mode]
        if row['commands'] != pairs[game, phone, 'base']['commands']:
            raise ValueError('Different camera command counts within pair')
        verify(row, clips / mode if clips else None)
        # This counts the JPEG body only. The packed representation has its
        # own size and run headers. They already count against the savings.
        count, original, compact, removed = row['bytes']
        if (not all(type(n) is int for n in row['bytes']) or count != len(row['rows'])
                or not 46 * count <= original <= 98304 * count
                or not 0 <= compact <= count or not 0 <= removed < original
                or (mode == 'base' and (compact or removed))
                or (mode == 'pack' and not (compact and 256 * compact <= removed < 98304 * compact))):
            raise ValueError('Invalid packing counters or wrong viewer mode')
        sizes = dict(row['desktop'])
        matched = [sizes[t] for t, _, _ in row['rows'] if t in sizes]
        unmatched = count - len(matched)
        if not 46 * unmatched <= original - sum(matched) <= 98304 * unmatched:
            raise ValueError('JPEG sizes disagree with desktop observer')
        take = row['phone_file']['media']
        timing = cadence(row['phone'])
        yield dict(game=game, phone=phone, mode=mode, commands=row['commands'],
                   received=count, packed=compact, matched=len(matched),
                   jpeg_bytes=original, payload_bytes=original - removed,
                   saved_pct=round(100 * removed / original, 2),
                   frames=timing['frames'], seconds=take['seconds'],
                   fps=round(timing['frames'] / take['seconds'], 2),
                   changed=take['changes'], gaps=timing['over250'], worst_ms=timing['max_ms'],
                   excess_pct=round(timing['excess250_ms'] / take['seconds'] / 10, 2),
                   **arrival_pauses(row['rows']),
                   max_read_ms=round(row['counts']['maxReadUs'] / 1000, 2),
                   max_handoff_ms=round(row['counts']['maxHandoffUs'] / 1000, 3),
                   pc_frames=len(row['pc']), pc_gaps=len(row['pc_file']['gaps']),
                   pc_worst_ms=row['pc_file']['media']['max_ms'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--clips', type=Path, help='Private exports grouped into base and pack folders')
    args = parser.parse_args()
    rows = list(compare(json.loads(gzip.decompress(args.file.read_bytes())), args.clips))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
