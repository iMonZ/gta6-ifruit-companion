"""Observe established Linux camera sockets and validate a congestion-control trial."""
import argparse
import bisect
import csv
import math
import re
import statistics
import subprocess
import sys
import time

FIELDS = ('arrival_us', 'peer', 'queue', 'rtt_ms', 'sent', 'retrans', 'acked',
          'cc', 'notsent', 'cwnd', 'unacked')


def parse(output, stamp, peers):
    """Parse ss -Hnti state established output. Keep aliases, never raw IPs."""
    lines = output.splitlines()
    if len(lines) % 2:
        raise ValueError('Incomplete ss sample')
    for header, info in zip(lines[::2], lines[1::2]):
        address, port = header.split()[-1].rsplit(':', 1)
        alias = peers.get(address.strip('[]'))
        if alias is None:
            continue
        numbers = dict(re.findall(r'(\w+):([\d.]+)', info))
        # Exclude small status exchanges. Window validation rejects ambiguity.
        if int(numbers.get('bytes_sent', 0)) < 500000:
            continue
        yield (stamp, f'{alias}:{int(port)}', int(header.split()[-3]), float(numbers['rtt']),
               int(numbers['bytes_sent']), int(numbers.get('bytes_retrans', 0)),
               int(numbers['bytes_acked']), info.split()[0], int(numbers.get('notsent', 0)),
               int(numbers['cwnd']), int(numbers.get('unacked', 0)))


def stalled_spans(rows):
    """Intervals with no observed ACK advance and data outstanding at each sample."""
    first = previous = None
    count = 0
    for row in rows:
        now = int(row['arrival_us'])
        waiting = int(row['unacked']) > 0
        if first is not None and (not waiting or int(row['acked']) != acked or now - previous > 250000):
            if count >= 3 and previous - first > 250000:
                yield first, previous
            first = None
        if waiting:
            if first is None:
                first, count, acked = now, 0, int(row['acked'])
            count += 1
        previous = now
    if first is not None and count >= 3 and previous - first > 250000:
        yield first, previous


def _samples(rows, alias, start, end):
    selected = [row for row in rows if row['peer'].startswith(alias + ':')
                and start <= int(row['arrival_us']) < end]
    if len(selected) < 2 or len({row['peer'] for row in selected}) != 1:
        raise ValueError('Need a single continuous peer')
    stamps = [int(row['arrival_us']) for row in selected]
    intervals = [b - a for a, b in zip(stamps, stamps[1:])]
    if min(intervals) <= 0 or max(*intervals, stamps[0] - start, end - stamps[-1]) > 500_000:
        raise ValueError('Unordered or missing TCP observations')

    def delta(key):
        counts = [int(row[key]) for row in selected]
        if any(b < a for a, b in zip(counts, counts[1:])):
            raise ValueError('TCP counter reset')
        return counts[-1] - counts[0]

    sent = delta('sent')
    acked = delta('acked')
    retrans = delta('retrans')
    if sent <= 0 or acked <= 0 or not 0 <= retrans <= sent:
        raise ValueError('Invalid TCP counters')
    return selected, stamps[-1] - stamps[0], sent, acked, retrans


def delivery(rows, alias, start, end):
    """Queue occupancy and TCP data rate for a stable camera socket, including retransmits."""
    selected, duration, sent, _, retrans = _samples(rows, alias, start, end)
    queue = sorted(int(row['queue']) for row in selected)
    if queue[0] < 0:
        raise ValueError('Negative send queue')
    return dict(tcp_samples=len(queue), queue_median=statistics.median(queue),
                queue_p95=queue[math.ceil(.95 * len(queue)) - 1],
                mbps=round(sent * 8 / duration, 3), retrans_pct=round(100 * retrans / sent, 3))


def window(rows, alias, start, end, policy):
    """Require the expected algorithm throughout one uninterrupted recording window."""
    if end <= start or policy not in ('bbr', 'cubic'):
        raise ValueError('Invalid sampling window or policy')
    selected, duration, sent, acked, retrans = _samples(rows, alias, start, end)
    if any(row['cc'] != policy for row in selected):
        raise ValueError('Socket policy mismatch')
    rtt = sorted(float(row['rtt_ms']) for row in selected)
    if not all(math.isfinite(value) and value >= 0 for value in rtt):
        raise ValueError('Invalid RTT')
    holds = [end_us - start_us for start_us, end_us in stalled_spans(selected)]
    return dict(tcp_samples=len(selected), tcp_window_ms=round(duration / 1000, 2),
                sent_bytes=sent, retrans_bytes=retrans, acked_bytes=acked,
                median_srtt_ms=round(statistics.median(rtt), 3),
                p95_srtt_ms=rtt[math.ceil(.95 * len(rtt)) - 1], peak_srtt_ms=rtt[-1],
                peak_queue_bytes=max(int(row['queue']) for row in selected),
                peak_unsent_bytes=max(int(row['notsent']) for row in selected),
                ack_holds=len(holds), ack_hold_ms=sum(holds) / 1000,
                longest_ack_hold_ms=max(holds, default=0) / 1000)


def paired_holds(rows, host, alias, partner, start, end, policy):
    """For each hold, count desktop pictures and ACK progress on the other phone."""
    if alias == partner:
        raise ValueError('Two distinct peers required')
    for peer in (alias, partner):
        window(rows, peer, start, end, policy)
    arrivals = sorted(int(r['arrival_us']) for r in host if start <= int(r['arrival_us']) < end)
    if not arrivals:
        raise ValueError('Missing desktop camera trace')
    primary = [r for r in rows if start <= int(r['arrival_us']) < end and r['peer'].startswith(alias + ':')]
    other = [r for r in rows if start <= int(r['arrival_us']) < end and r['peer'].startswith(partner + ':')]

    def matching_ack(when):
        # Older samplers stamped each socket separately during the same ss dump.
        nearest = min(other, key=lambda r: abs(int(r['arrival_us']) - when))
        if abs(int(nearest['arrival_us']) - when) > 2000:
            raise ValueError('Unmatched peer observation')
        return int(nearest['acked'])

    for first, last in stalled_spans(primary):
        pictures = bisect.bisect_left(arrivals, last) - bisect.bisect_left(arrivals, first)
        yield dict(offset_ms=(first - start) / 1000, duration_ms=(last - first) / 1000,
                   desktop_pictures=pictures, partner_acked_bytes=matching_ack(last) - matching_ack(first))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--port', type=int)
    mode.add_argument('--window', nargs=5, metavar=('TRACE', 'ALIAS', 'START_US', 'END_US', 'CC'))
    parser.add_argument('--peer', action='append', metavar='ALIAS=IP')
    parser.add_argument('--holds', nargs=2, metavar=('PARTNER', 'HOST_TRACE'))
    args = parser.parse_args()
    if args.window:
        if args.peer:
            parser.error('Use --peer for collection only')
        trace, alias, start, end, policy = args.window
        with open(trace, newline='') as source:
            if args.holds:
                partner, host = args.holds
                with open(host, newline='') as pictures:
                    events = paired_holds(list(csv.DictReader(source)), csv.DictReader(pictures),
                                          alias, partner, int(start), int(end), policy)
                    writer = csv.DictWriter(sys.stdout, lineterminator='\n',
                                            fieldnames=('offset_ms', 'duration_ms', 'desktop_pictures',
                                                        'partner_acked_bytes'))
                    writer.writeheader()
                    writer.writerows(events)
                return
            result = window(csv.DictReader(source), alias, int(start), int(end), policy)
        output = csv.DictWriter(sys.stdout, fieldnames=result.keys(), lineterminator='\n')
        output.writeheader()
        output.writerow(result)
        return
    if args.holds:
        parser.error('Use --holds with --window')
    if not args.peer or not 1 <= args.port <= 65535:
        parser.error('Supply a valid port and at least one --peer')
    peers = {}
    for value in args.peer:
        alias, _, address = value.partition('=')
        if not re.fullmatch(r'[A-Za-z0-9_-]+', alias) or not address or address in peers or alias in peers.values():
            parser.error('Each peer needs a unique alias and address')
        peers[address] = alias
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(FIELDS)
    while True:
        sample = subprocess.check_output(['ss', '-Hnti', 'state', 'established', 'sport = :' + str(args.port)],
                                         text=True)
        writer.writerows(parse(sample, time.monotonic_ns() // 1000, peers))
        sys.stdout.flush()
        time.sleep(.15)


if __name__ == '__main__':
    main()
