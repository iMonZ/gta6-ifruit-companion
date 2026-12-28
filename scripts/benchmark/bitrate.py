"""Compare the encoder controls, Android FrameTimeline and Vodka GPU probes."""

from collections import defaultdict
import csv
from pathlib import Path
import sys

import numpy as np

from analyze import groups, stats


def rates(rows):
    pts, target, key, size, supported, adaptive = rows.T
    if (
        np.any(size <= 0)
        or np.any(target < 900_000)
        or np.any(target > 1_800_000)
        or np.any((key != 0) & (key != 1))
        or np.ptp(adaptive)
        or not np.any(key)
    ):
        raise ValueError("Invalid encoder window")
    keys = size[key == 1]
    return dict(
        adaptive=int(adaptive[0]),
        pictures=len(pts),
        keys=len(keys),
        changes=int(np.count_nonzero(np.diff(target))),
        min_kbps=int(target.min() // 1000),
        max_kbps=int(target.max() // 1000),
        rejected=int(np.any(supported == 0)),
        **stats("target_kbps", target / 1000),
        **stats("key_bytes", keys, (50, 95, 100)),
        **stats("predicted_bytes", size[key == 0]),
        **stats("key_datagrams", (keys + 1159) // 1160),
        over_budget=int(sum(keys > 32768)),
    )


def bursts(rows, codec, relay):
    # Compare intervals on each endpoint's own clock. A sequence number
    # alone is ambiguous after a reconnect. Require the same capture stamp,
    # picture size and full, unique fragment set on the receiving side.
    keys = {pts: size for pts, _, key, size, *_ in rows if key}
    received = {
        (int(n), int(stamp)): int(size) for _, n, stamp, size in relay["complete"]
    }
    packets = defaultdict(list)
    for _, n, frag, _, kernel, _ in relay["packet"]:
        packets[int(n)].append((int(frag), int(kernel)))
    writes, arrivals = [], []
    pending = None
    for line in codec:
        kind, *fields = line.split()
        if kind == "output":
            pending = keys.get(int(fields[0]))
        elif kind in ("input", "tcp", "udp"):
            if kind == "udp" and pending is not None:
                n, stamp, start, end = map(int, fields)
                if end < start:
                    raise ValueError("Reversed UDP write")
                writes.append((end - start) / 1000)
                fragments = packets[n]
                if received.get((n, stamp)) == pending and sorted(
                    f for f, _ in fragments
                ) == list(range((pending + 1159) // 1160)):
                    times = [t for _, t in fragments]
                    arrivals.append((max(times) - min(times)) / 1000)
            pending = None
    return dict(
        key_writes=len(writes),
        key_receipts=len(arrivals),
        **stats("key_write_ms", writes),
        **stats("key_arrival_span_ms", arrivals),
    )


def compositor(rows, replay):
    # SurfaceFlinger reports the physical display frame linked to the app
    # surface by display token. Projection and physical refresh can overlap.
    start, ready, sf, present, stuffed, late = rows.T
    if np.any(start > ready) or np.any(sf > present):
        raise ValueError("Reversed frame timing")
    # Keep only replay stamps whose entire 1 ms bucket fits a single app slice.
    # The test player timestamps its draw with elapsedRealtime in milliseconds.
    matches = []
    for stamp, pump in replay.items():
        ns = stamp * 1_000_000
        indices = np.flatnonzero((start <= ns) & (ready >= ns + 1_000_000))
        if len(indices) == 1:
            i = indices[0]
            matches.append((pump - stamp, pump - sf[i] / 1e6, pump - present[i] / 1e6))
    phases = np.array(matches).reshape((-1, 3))
    return dict(
        frames=len(rows),
        buffer_stuffing=int(sum(stuffed)),
        late_display=int(sum(late)),
        **stats("app_work", (ready - start) / 1e6),
        **stats("ready_to_sf", (sf - ready) / 1e6),
        **stats("sf_to_present", (present - sf) / 1e6),
        **stats("app_to_present", (present - start) / 1e6),
        matches=len(matches),
        **stats("stamp_to_pump", phases[:, 0]),
        **stats("sf_to_pump", phases[:, 1]),
        **stats("pump_minus_present", phases[:, 2]),
    )


def queue(rows):
    # Microseconds. Reject calibrations outside the bracketing QPC readings
    # with 100 us tolerance for clock conversion and sampling uncertainty.
    wall, rev, wait, copy, span, offset = rows.T
    valid = (
        (span >= 0)
        & (span <= 1000)
        & (offset >= -100)
        & (offset <= span + 100)
        & (copy >= 0)
        & (wait >= -100)
    )
    return dict(
        probes=len(wall),
        calibrated=int(sum(valid)),
        **stats("calibration_us", span),
        **stats("submit_to_copy_ms", wait[valid] / 1000, (50, 95, 100)),
        **stats("barriers_and_copy_us", copy[valid]),
    )


def main(root, metric):
    writer = None
    for path in sorted(Path(root).glob("*/" + metric)):
        rows = np.loadtxt(path, ndmin=2, dtype=float if metric == "gpu" else np.int64)
        if metric == "sf":
            replay = {}
            pending = None
            for line in (path.parent / "codec").read_text().splitlines():
                kind, *values = line.split()
                if kind == "input":
                    pending = int(values[0])
                elif kind in ("udp", "tcp") and pending is not None:
                    replay.setdefault(pending, int(values[1]))
                    pending = None
            data = compositor(rows, replay)
        else:
            data = {"rates": rates, "gpu": queue}[metric](rows)
        if metric == "rates":
            data.update(
                bursts(
                    rows,
                    (path.parent / "codec").read_text().splitlines(),
                    groups(path.parent / "relay"),
                )
            )
        row = dict(trial=path.parent.name, **data)
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
    if writer is None:
        raise ValueError("No measurements")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
