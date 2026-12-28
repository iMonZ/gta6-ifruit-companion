"""Match recorded pauses to publication IDs on the host and on one phone."""
from bisect import bisect_left, bisect_right
from itertools import pairwise


def gaps(host, reads, admitted, saved):
    """All times in microseconds. One camera route. No queue overruns.

    host: strictly increasing publication timestamps observed on a separate stream.
    reads: (publication, elapsed read completion, mapped presentation time).
    admitted: exact queue replay timestamps, including the opening still.
    saved: actual MP4 packet timestamps in presentation order.
    """
    if not host or any(a >= b for a, b in pairwise(host)):
        raise ValueError('Unordered or empty host trace')
    if (not reads or any(s >= t or a > b for (s, a, _), (t, b, _) in pairwise(reads))):
        raise ValueError('Unordered or empty handset trace')
    if (len(admitted) != len(saved) or not saved or saved[0] != 0 or admitted[0] != 0
            or any(a >= b for a, b in pairwise(saved))
            or any(a >= b for a, b in pairwise(admitted))
            or any(abs(a - b) > 1000 for a, b in zip(admitted, saved))):
        raise ValueError('Movie does not match queue replay')
    # Reject ambiguous mappings rather than choosing a convenient neighbor.
    positions = {}
    for idx, (_, _, stamp) in enumerate(reads):
        positions[stamp] = None if stamp in positions else idx
    indices = [positions.get(t) for t in admitted[1:]]
    if any(i is None for i in indices) or any(a >= b for a, b in pairwise(indices)):
        raise ValueError('Ambiguous or missing source for a saved picture')

    events = []
    for i, (start, stop) in enumerate(pairwise(saved)):
        if stop - start <= 250_000:
            continue
        event = dict(frame=i, pts_us=start, gap_us=stop - start)
        # The opening still came from the live decoder before the tap.
        # Its publication ID was not captured by the recording queue.
        if i == 0:
            events.append(dict(event, kind='opening'))
            continue
        left, right = indices[i - 1:i + 1]
        a, x, _ = reads[left]
        b, y, _ = reads[right]
        if a < host[0] or b > host[-1]:
            raise ValueError('Host trace does not bracket a long interval')
        between = host[bisect_right(host, a):bisect_left(host, b)]
        received = {s for s, _, _ in reads[left + 1:right]}
        missing = [s for s in between if s not in received]
        if missing:
            kind = 'host_only'
        elif received:
            kind = 'reader'
        else:
            kind = 'neither'
        events.append(dict(event, kind=kind, publication_us=b - a, arrival_us=y - x,
                           host_between=len(between), phone_between=len(received),
                           host_only=len(missing)))
    return events


def main():
    import argparse
    import csv
    import gzip
    import json
    import sys

    from camera_age import measure

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', help='Compressed JSON array of per-clip observations')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--age', action='store_true', help='Report held picture ages')
    mode.add_argument('--input', nargs=3, metavar=('GAME', 'TRIAL', 'PHONE'),
                      help='Print input for replay_clip_clock.sh')
    args = parser.parse_args()
    with gzip.open(args.trace, 'rt') as stream:
        clips = json.load(stream)
    rows = []
    for clip in clips:
        label = {key: clip[key] for key in ('game', 'trial', 'quality', 'phone')}
        if args.input:
            if args.input == [clip['game'], str(clip['trial']), clip['phone']]:
                for source, elapsed, _ in clip['reads']:
                    print(source, elapsed)
                return
        elif args.age:
            age = measure(clip['handoffs'], clip['clocks'], 0, clip['stop'])
            rows.append(dict(label, **age))
        else:
            events = gaps(clip['host'], clip['reads'], clip['admitted'], clip['saved'])
            rows.extend(dict(label, **event) for event in events)
    if args.input:
        parser.error('No such clip')
    fields = list(dict.fromkeys(key for row in rows for key in row))
    if fields:
        writer = csv.DictWriter(sys.stdout, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
