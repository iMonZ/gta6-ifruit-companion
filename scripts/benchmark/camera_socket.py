"""Match Android JPEG pauses to TLS read intervals and conservative host TCP samples."""
import argparse
from bisect import bisect_left
import csv
import gzip
import json
from pathlib import Path
import statistics
import struct
import sys


def unpack(data, zero, start):
    """Decode a snapshot of a running preview. Ignore at most one unfinished row."""
    records = struct.iter_unpack('>5q', data[:len(data) // 40 * 40])
    result = [[], [], []]
    for kind, a, b, cpu, value in records:
        if kind not in (0, 1, 2):
            raise ValueError('Unknown preview record')
        suffix = [[value], [cpu, value], [value - start]][kind]
        result[kind].append([a - zero, b - zero] + suffix)
    return result


def bounds(clocks, stop):
    # Android uptime is truncated to 10 ms. Intersect all feasible phone minus
    # desktop offsets, allowing an extra 5 ms either way for short-run drift.
    if (len(clocks) != 8 or stop <= 0 or clocks[3][1] > 0 or clocks[4][0] < stop
            or any(a > b for a, b, _ in clocks)
            or any(x[1] > y[0] or x[2] > y[2] for x, y in zip(clocks, clocks[1:]))):
        raise ValueError('Need four clock samples on either side of the recording')
    low = max(u - b for a, b, u in clocks) - 5000
    high = min(u + 10000 - a for a, b, u in clocks) + 5000
    if high <= low:
        raise ValueError('Inconsistent clocks')
    return low, high


def interior(rows, begin, end):
    """Only use samples whose entire measurement falls within the interval."""
    i = bisect_left(rows, [begin])
    j = bisect_left(rows, [end])
    return [r for r in rows[i:j] if r[1] <= end]


def largest_hole(rows, begin, end):
    # Includes polling overhead and both edges.
    return max(b - a for a, b in zip([begin] + [r[0] for r in rows],
                                     [r[1] for r in rows] + [end]))


def events(data, extra_us=0):
    stop = data['stop']
    low, high = bounds(data['clocks'], stop)
    if extra_us < 0:
        raise ValueError('Clock padding must be nonnegative')
    low -= extra_us
    high += extra_us
    frames, reads, queue, tcp = (data[k] for k in ('frames', 'reads', 'queue', 'tcp'))
    for rows in (frames, reads, queue, tcp):
        if (not rows or any(a > b for a, b, *_ in rows)
                or any(x[1] > y[0] for x, y in zip(rows, rows[1:]))):
            raise ValueError('Missing or overlapping observations')
    if any(x[2] >= y[2] for x, y in zip(frames, frames[1:])):
        raise ValueError('Unordered source')
    if (not any(b <= reads[0][0] and v > 0 for a, b, v in queue)
            or min(v for a, b, v in queue) < 0):
        raise ValueError('Missing raw socket positive control')
    if (frames[0][1] > low or frames[-1][1] < stop + high
            or queue[0][0] > low or queue[-1][1] < stop + high):
        raise ValueError('Incomplete handset window')
    if any(c < 0 or n <= 0 for a, b, c, n in reads):
        raise ValueError('Invalid read')
    if any(x[4] > y[4] or x[5] > y[5] for x, y in zip(tcp, tcp[1:])):
        raise ValueError('TCP counters moved backwards')
    for (_, last, prev), (begin, end, source) in zip(frames, frames[1:]):
        gap = end - last
        if gap <= 250000 or last < high or end > stop + low:
            continue
        calls = interior(reads, begin, end)
        if not calls:
            raise ValueError('Missing TLS calls during pause')
        a, b, cpu, size = max(calls, key=lambda x: x[1] - x[0])
        q = interior(queue, a, b)
        # If phone time = host time + offset, the latest possible start on
        # the host uses the smallest offset. Trim the opposite way at the end.
        left, right = a - low, b - high
        samples = interior(tcp, left, right)
        observed = (len(samples) >= 3 and largest_hole(samples, left, right) <= 75000
                    and samples[-1][0] - samples[0][1] >= 50000)
        row = dict(phone=data['phone'], run=data['run'], source_us=source,
                   gap_us=gap, source_delta_us=source - prev,
                   tls_us=sum(y - x for x, y, _, _ in calls),
                   tls_cpu_us=sum(c for _, _, c, _ in calls),
                   longest_us=b - a, read_bytes=size, probes=len(q),
                   readable=sum(v > 0 for _, _, v in q),
                   probe_hole_us=largest_hole(q, a, b),
                   tcp_samples=len(samples), acked=None, ack_kbps=None,
                   min_outstanding=None, retrans=None, window_room=None)
        if observed:
            first, final = samples[0], samples[-1]
            ack = final[4] - first[4]
            # Upper estimate using the smallest possible elapsed time.
            row.update(acked=ack, ack_kbps=round(8000 * ack / (final[0] - first[1])),
                       min_outstanding=min(r[2] - r[3] for r in samples),
                       retrans=final[5] - first[5])
            if all(len(r) == 12 for r in samples):
                # cwnd in segments, advertised receive window in bytes.
                row['window_room'] = int(all(r[9] < r[6] and r[2] - r[3] < r[8]
                                             for r in samples))
        yield row


def summarize(rows):
    observed = [r for r in rows if r['acked'] is not None]
    windows = [r['window_room'] for r in observed if r['window_room'] is not None]
    return dict(pauses=len(rows), short_source=sum(r['source_delta_us'] <= 100000 for r in rows),
                min_tls_pct=round(100 * min(r['tls_us'] / r['gap_us'] for r in rows), 2),
                max_cpu_pct=round(100 * max(r['tls_cpu_us'] / r['gap_us'] for r in rows), 2),
                readable=sum(r['readable'] for r in rows), probes=sum(r['probes'] for r in rows),
                measured=len(observed), ack_progress=sum(r['acked'] > 0 for r in observed),
                median_kbps=statistics.median(r['ack_kbps'] for r in observed) if observed else None,
                outstanding=sum(r['min_outstanding'] > 0 for r in observed),
                retransmitted=sum(r['retrans'] > 0 for r in observed),
                extended=len(windows), window_room=sum(windows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('--extra-us', type=int, default=0,
                        help='widen clock uncertainty on each side')
    parser.add_argument('--summary', action='store_true')
    args = parser.parse_args()
    with gzip.open(args.trace) as f:
        sessions = json.load(f)
    rows = [r for s in sessions for r in events(s, args.extra_us)]
    if args.summary and rows:
        phones = sorted({s['phone'] for s in sessions})
        rows = [dict(phone=p, **summarize(group)) for p in phones + ['All']
                if (group := [r for r in rows if p == 'All' or r['phone'] == p])]
    if rows:
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
