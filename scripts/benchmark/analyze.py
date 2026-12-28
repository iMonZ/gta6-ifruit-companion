"""Summarize sanitized 0.9.0 timing logs, retaining repeated display observations."""

from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys

import numpy as np


def groups(path):
    result = defaultdict(list)
    for line in path.read_text().splitlines():
        kind, *values = line.split()
        result[kind].append(values)
    return result


def gaps(times, limit=100):
    return [(a, b) for a, b in zip(times, times[1:]) if b - a > limit]


def active_pairs(times, alternate):
    """Indices of consecutive receipts without intervening video on the other path."""
    for i, (a, b) in enumerate(zip(times, times[1:])):
        j = bisect_right(alternate, a)
        if j == len(alternate) or alternate[j] >= b:
            yield i


def waits(packets, limit=100):
    """A queue of packets blocked at the same time is one host event."""
    spans = []
    for a, b in sorted(packets):
        if b - a <= limit:
            continue
        if spans and a <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], b))
        else:
            spans.append((a, b))
    return spans


def stages(age, codec):
    # Several encoder submissions can show the same stripe. Keep the last
    # completed submission per stamp, as in the original camera comparisons.
    outputs = {int(pts): int(b) for pts, b, _ in codec["output"]}
    timing = {
        int(s): (int(a), outputs[int(pts)])
        for s, a, pts in codec["input"]
        if int(pts) in outputs
    }
    rows = []
    for _, s, ms, *_ in age:
        if s in timing:
            a, b = timing.pop(s)
            rows.append((b - a, s + ms - b, s + ms - a))
    return np.asarray(rows).T


def stats(field, values, percentiles=(50, 95), digits=2):
    return {
        f"{field}_p{q}" if q < 100 else f"{field}_max": round(
            float(np.percentile(values, q)), digits
        )
        if len(values)
        else ""
        for q in percentiles
    }


def summarize(d):
    meta = groups(d / "time")
    relay = groups(d / "relay")
    codec = groups(d / "codec")
    pings = groups(d / "ping")
    rtt, offset = min(
        (float(b) - float(a), float(u) - (float(a) + float(b)) / 2)
        for a, b, u in meta["clock"]
    )
    epoch = np.loadtxt(d / "epoch", dtype=np.int64)
    delta = np.mean(epoch[:, 0] - epoch[:, 1]) / 1e6
    # Express all event times in the host's wall clock (ms).
    shift = delta - offset
    first, last = meta["traffic"][0], meta["traffic"][-1]
    start, end = float(first[0]) + delta, float(last[0]) + delta
    duration = end - start
    received = sum(map(int, last[1:])) - sum(map(int, first[1:]))
    if received < 0 or not first[1:] or not last[1:]:
        raise ValueError(f"{d.name}: invalid TCP counters")
    age = np.loadtxt(d / "age.csv", delimiter=",", ndmin=2)
    encoder, post, visible = stages(age, codec)
    frames = np.array(meta["frame"], float)
    hud = meta["hud"]
    if (d / "hud.txt").exists():
        hud = [line.split() for line in (d / "hud.txt").read_text().splitlines()]
    desktop = [float(t) for _, fps, t in hud if abs(float(fps) * float(t) - 1000) < 50]
    packets = relay["packet"]
    incoming = sum(int(p[3]) for p in packets)
    tcp = relay["tcp"]
    udp = relay["udp"]
    late = relay["late"]
    tcp_count = len(tcp) + len(late)
    if not (tcp_count or udp):
        raise ValueError(f"{d.name}: empty relay trace")
    actual = "Mixed" if tcp_count and packets else "UDP" if udp else "TCP"
    summary = dict(
        trial=d.name,
        game="Vodka" if d.name.startswith("vod-") else "PengVIn",
        phone="REDMAGIC" if "-r-" in d.name else "Fold7",
        requested=d.name.split("-")[-1].upper(),
        actual=actual,
        seconds=round(duration / 1000, 3),
        captures=len(frames),
        matched=len(age),
        distinct=len(set(age[:, 1])),
        stage_matches=len(post),
        coverage_pct=round(100 * len(age) / len(frames), 2),
        clock_min_ms=round(rtt, 2),
        **stats("encode", encoder),
        **stats("output_to_seen", post, (50, 95, 99)),
        **stats("encode_start_to_seen", visible),
        **stats("age", age[:, 2], (50, 95, 99, 100)),
        over_250=int(sum(age[:, 2] > 250)),
        **stats("desktop", desktop),
        hud_samples=len(desktop),
        **stats("capture", age[:, 4]),
        capture_pause_max=round(max(frames[1:, 1] - frames[:-1, 2]), 2),
        mbps=round(0.008 * (received + incoming) / duration, 3),
        tls_bytes=received,
        udp_bytes=incoming,
        udp_packets=len(packets),
        udp_pictures=len(udp),
        tcp_pictures=tcp_count,
        late_tcp=len(late),
        refreshes=sum(row[4] == "205" for row in udp + tcp) + len(late),
        sequence_gaps=sum(row[-1] == "true" for row in udp),
        **stats(
            "reply",
            [int(row[2]) - int(row[1]) for row in udp + tcp if row[4] == "204"],
            (95, 100),
        ),
    )

    # Keep TCP body completions separate from authenticated UDP kernel arrivals.
    packet_times = [(int(p[4]) / 1e3, int(p[5]) / 1e3) for p in packets]
    if any(a <= 0 or b < a for a, b in packet_times):
        raise ValueError(f"{d.name}: invalid socket timestamps")
    wait_ms = [b - a for a, b in packet_times]
    arrival = sorted((int(p[4]) / 1e3, int(p[1])) for p in packets)
    body = sorted([int(row[1]) for row in tcp] + [int(row[0]) for row in late])
    writes = {
        kind: [(int(n), int(a) / 1e3, int(b) / 1e3) for n, stamp, a, b in codec[kind]]
        for kind in ("udp", "tcp")
    }
    # UDP sequence numbers restart on a new session. Avoid attributing a
    # post-retry write to an earlier gap with the same sequence number.
    counts = Counter(n for n, _, _ in writes["udp"])
    write_end = {n: b for n, _, b in writes["udp"] if counts[n] == 1}
    arrivals = [t for t, _ in arrival]
    udp_pairs = list(active_pairs(arrivals, body))
    body_pairs = list(active_pairs(body, arrivals))
    ends = sorted(
        b + shift
        for rows in writes.values()
        for _, a, b in rows
        if start <= b + shift <= end
    )
    durations = [
        b - a
        for rows in writes.values()
        for _, a, b in rows
        if start <= b + shift <= end
    ]
    outputs = [int(b) + shift for _, b, _ in codec["output"]]
    ping = {
        k: [(float(t), float(r)) for t, n, r in pings[k]]
        for k in ("phone", "router", "uplink")
    }
    station = np.loadtxt(d / "transport")
    station = station[(station[:, 0] + delta >= start) & (station[:, 0] + delta <= end)]
    latch = (
        np.loadtxt(d / "latches", ndmin=2)
        if (d / "latches").exists()
        else np.empty((0, 5))
    )

    pressure = d / "pressure"
    system = (
        np.loadtxt(pressure, ndmin=2)
        if pressure.exists() and pressure.stat().st_size
        else np.empty((0, 10))
    )
    if len(system):
        system[:, 0] += delta

    def counter(index):
        return int(np.maximum(0, np.diff(station[:, index])).sum())

    diagnostic = dict(
        trial=d.name,
        writes=len(ends),
        pressure_seconds=round(np.ptp(system[:, 0]) / 1000, 2) if len(system) else "",
        available_min_mib=round(min(system[:, 1]) / 1024) if len(system) else "",
        swap_in_pages=int(np.ptp(system[:, 2])) if len(system) else "",
        swap_out_pages=int(np.ptp(system[:, 3])) if len(system) else "",
        memory_full_ms=round(np.ptp(system[:, 5]) / 1000, 2) if len(system) else "",
        io_full_ms=round(np.ptp(system[:, 7]) / 1000, 2) if len(system) else "",
        write_gaps=len(gaps(ends)),
        **stats("write", durations, (95, 100), 3),
        **stats("write_spacing", np.diff(ends), (95, 100)),
        **stats(
            "arrival_spacing",
            [arrivals[i + 1] - arrivals[i] for i in udp_pairs],
            (100,),
            3,
        ),
        **stats("socket_wait", wait_ms, (99, 100), 3),
        queued_over_50=sum(t > 50 for t in wait_ms),
        **stats("tcp_spacing", [body[i + 1] - body[i] for i in body_pairs], (95, 100)),
        signal_min=int(min(station[:, 4])),
        tx_retries=counter(5),
        tx_failed=counter(6),
        beacon_loss=counter(7),
        tcp_ooo=counter(8),
        host_retrans_bytes=counter(9),
        latches=len(latch),
        changed=int(sum(latch[:, 1] != latch[:, 2])),
        **stats("submit_spacing", np.diff(latch[:, 0]), (95, 100)),
    )
    for key, series in ping.items():
        diagnostic.update(stats(key, [r for _, r in series], (50, 95, 100)))
        diagnostic[key + "_samples"] = len(series)
    events = []
    intervals = [("socket", a, b, None) for a, b in waits(packet_times)]
    for i in body_pairs:
        if body[i + 1] - body[i] > 100:
            intervals.append(("body", body[i], body[i + 1], None))
    for i in udp_pairs:
        (a, n), (b, m) = arrival[i], arrival[i + 1]
        if b - a > 100:
            spacing = (
                write_end[m] - write_end[n]
                if m in write_end and n in write_end
                else None
            )
            intervals.append(("arrival", a, b, spacing))
    # Count distinct picture numbers in the first 10 ms after a silence.
    # A large burst can be observed even if the publisher skips stale frames.
    for kind, a, b, spacing in sorted(intervals, key=lambda row: row[1]):
        # Shrink both edges for a sensitivity check on phone clock alignment.
        guard = rtt / 2 + 10
        record = dict(
            trial=d.name,
            kind=kind,
            start_ms=round(a - start, 3),
            gap_ms=round(b - a, 3),
            outputs=sum(a < t < b for t in outputs),
            writes=sum(a < t < b for t in ends),
            interior_writes=sum(a + guard < t < b - guard for t in ends),
            adjacent_write_ms="" if spacing is None else round(spacing, 3),
        )
        record["burst_pictures_10ms"] = (
            len({n for t, n in arrival if b <= t < b + 10}) if kind == "arrival" else ""
        )
        for label, ticks in [
            ("capture", frames[:, 1] + delta),
            ("submit", latch[:, 0]),
        ]:
            overlap = (ticks[1:] >= a) & (ticks[:-1] <= b)
            record[label + "_gap_ms"] = (
                round(max(np.diff(ticks)[overlap]), 2) if overlap.any() else ""
            )
        for key, series in ping.items():
            record[key + "_peak"] = max(
                (r for t, r in series if t >= a and t - r <= b), default=""
            )
        events.append(record)
    for kind in ("arrival", "socket", "body"):
        diagnostic[kind + "_gaps"] = sum(e["kind"] == kind for e in events)
    return summary, diagnostic, events


def export(data, destination):
    summaries, diagnostics, events = [], [], []
    for d in sorted(data.iterdir()):
        if not (d / "age.csv").exists():
            continue
        summary, diagnostic, rows = summarize(d)
        summaries.append(summary)
        diagnostics.append(diagnostic)
        events.extend(rows)
    if not summaries:
        raise ValueError("No completed trials")
    for label, table in [
        ("wifi", summaries),
        ("receiver", diagnostics),
        ("events", events),
    ]:
        with (destination / f"ram-090-{label}.csv").open("w", newline="") as f:
            if table:
                writer = csv.DictWriter(f, fieldnames=table[0], lineterminator="\n")
                writer.writeheader()
                writer.writerows(table)


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
