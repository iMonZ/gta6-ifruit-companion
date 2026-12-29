"""Compare completed PengVIn readbacks with saved Camera Pro video cadence."""
import argparse
import gzip
import json
import math
from pathlib import Path

import record_timeline
import recording_exit


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def overlap(run, desktop):
    """Estimate the union of acquisition time inside long publication intervals."""
    arrivals = run["observer_us"]
    if len(arrivals) != len(run["desktop"]) or any(a >= b for a, b in zip(arrivals, arrivals[1:])):
        raise ValueError("Missing or unordered local observations")
    # Publication uses process-relative Instant, observation and grab start use
    # host monotonic time. Minimum receive lag is still an upper bound on offset.
    offset = min(a - p for a, p in zip(arrivals, run["desktop"]))
    windows = [(a + offset, b + offset) for a, b in zip(desktop, desktop[1:]) if b - a > 250000]
    intervals = sorted((g[0], g[0] + g[4]) for g in run["captures"])
    total = 0
    for start, stop in windows:
        for left, right in intervals:
            if left >= stop:
                break
            total += max(0, min(right, stop) - max(left, start))
            start = max(start, right)
    return dict(publication_pauses=len(windows), publication_pause_us=sum(b - a for a, b in windows),
                allocation_overlap_us=total)


def measure(run, clips=None):
    """Captures cover the pan. Phone samples cover the slightly longer recording."""
    enabled = run["reuse"]
    duration = run["duration_us"]
    grabs = run["captures"]
    if not grabs or type(enabled) is not bool or not 48_000_000 <= duration < 49_000_000:
        raise ValueError("Missing readbacks or wrong replay length")
    for t, side, mode, hit, acquire, submit, wait, callback in grabs:
        if (not 0 <= t < duration or side != 1080 or mode != enabled
                or hit not in (0, 1) or hit > mode or min(acquire, submit, wait, callback) < 0):
            raise ValueError("Mixed mode, resolution or invalid stage timing")
    hits = sum(g[3] for g in grabs)
    if enabled and not hits:
        raise ValueError("Reuse was requested but never observed")
    pressure = run["pressure"]
    if len(pressure) < 2 or pressure[0][0] > 0 or pressure[-1][0] < duration:
        raise ValueError("Missing pressure coverage")
    for a, b in zip(pressure, pressure[1:]):
        if (len(a) != 12 or len(b) != 12 or not 0 < b[0] - a[0] <= 250000
                or any(x > y for x, y in zip(a[1:8], b[1:8]))):
            raise ValueError("Pressure counter reset, clock error or sampling gap")
    left = max(p for p in pressure if p[0] <= 0)
    right = min(p for p in pressure if p[0] >= duration)
    counters, rows, times = run["counters"], run["rows"], run["times"]
    record_timeline.validate_samples(rows, counters, allow_heartbeat=True)
    # After a long silence the stream can send the same publication again.
    # Keep every arrival in evidence. Count only distinct publications for gaps.
    unique = [r for i, r in enumerate(rows) if i == 0 or rows[i - 1][0] != r[0]]
    desktop = [v for i, v in enumerate(run["desktop"]) if i == 0 or run["desktop"][i - 1] != v]
    summary = record_timeline.summarize(unique, times, desktop, [])
    media = run["media"]
    if (media["changes"] <= 0 or len(times) != media["frames"] or counters["encoded"] != len(times)
            or media["over250"] != len(summary["pauses"])
            or recording_exit.long_gaps([(t, None) for t in times]) != run["gaps"]
            or summary["observed_matches"] != len(unique)):
        raise ValueError("Motion, desktop or recording evidence does not match")
    if clips:
        name = f"{run['handset']}-{run['take']}.mp4"
        if Path(name).name != name:
            raise ValueError("Expected a plain clip name")
        packets = recording_exit.verify_clip(run, clips / name)
        if [t for t, _ in packets] != times:
            raise ValueError("Packet timestamps changed")
    total = [sum(g[4:]) for g in grabs]
    return dict(phone=run["handset"], take=run["take"], reuse=enabled, captures=len(grabs), hits=hits,
                p95_acquire_us=p95([g[4] for g in grabs]), p95_total_us=p95(total),
                max_acquire_us=max(g[4] for g in grabs), max_total_us=max(total),
                acquire_over250=sum(g[4] > 250000 for g in grabs),
                total_over250=sum(t > 250000 for t in total),
                game_stalled_us=right[2] - left[2], pressure_window_us=right[0] - left[0],
                compactions=right[4] - left[4], game_faults=right[7] - left[7],
                frames=len(times), changes=media["changes"], received=len(rows), repeats=len(rows) - len(unique),
                pauses=len(summary["pauses"]), desktop_pauses=sum(
                    gap.get("largest_observed_step_us", 0) > 250000 for gap in summary["pauses"]),
                max_interval_us=max(b - a for a, b in zip(times, times[1:])), **overlap(run, desktop))


def compare(runs, clips=None):
    expected = {(phone, i): (phone == "Fold7") == (i in (1, 4))
                for phone in ("Fold7", "REDMAGIC") for i in range(1, 5)}
    if len(runs) != len(expected) or len({r["sha256"] for r in runs}) != len(expected):
        raise ValueError("Incomplete comparison or duplicate movie")
    commands = {}
    results = []
    for run in runs:
        phone = run["handset"]
        if (expected.pop((phone, run["take"]), None) is not run["reuse"]
                or run["commands"] <= 0 or commands.setdefault(phone, run["commands"]) != run["commands"]):
            raise ValueError("Unexpected order or replay length")
        results.append(measure(run, clips))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--clips", type=Path)
    args = parser.parse_args()
    with gzip.open(args.evidence) as stream:
        for result in compare(json.load(stream), args.clips):
            print(json.dumps(result))
