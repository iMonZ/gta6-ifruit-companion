"""Match a Camera Pro recording probe against a decoded clip and a desktop observer."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import median

import recording_exit
from camera_decisions import ACTIONS


def read_samples(lines, route, counters, *, allow_heartbeat=False):
    rows = []
    for line in lines:
        if not line.startswith("samples "):
            continue
        _, key, offset, *fields = line.split()
        if int(key) != route:
            continue
        if int(offset) != len(rows) or not fields or len(fields) % 3:
            raise ValueError("Missing or repeated sample batch")
        values = iter(map(int, fields))
        rows.extend(zip(values, values, values))
    validate_samples(rows, counters, allow_heartbeat=allow_heartbeat)
    return rows


def validate_samples(rows, counters, *, allow_heartbeat=False):
    if not rows or len(rows) != counters["received"]:
        raise ValueError("Incomplete phone timeline")
    if counters["overflow"] or counters["timed"] + counters["beforeStart"] != len(rows):
        raise ValueError("Requires timed pictures and no encoder queue overflow")
    if sum(pts >= 0 for _, _, pts in rows) != counters["sampled"]:
        raise ValueError("Wrong sample count")
    previous, end, last = 0, 0, 0
    for source, arrival, pts in rows:
        heartbeat = allow_heartbeat and source == previous and source > 0 and pts == -1
        if (source <= previous and not heartbeat) or arrival < end or pts < -1:
            raise ValueError("Invalid source or arrival time")
        if pts >= 0:
            if pts <= last:
                raise ValueError("Non-increasing sample times")
            last = pts
        previous, end = source, arrival


def summarize(rows, times, desktop, decisions):
    """Separate arrival pauses from clip pauses. Times are integer microseconds."""
    selected = [(s, pts) for s, _, pts in rows if pts >= 0]
    # The encoder also submits the visible picture at Record with PTS zero.
    if (not selected or len(times) != len(selected) + 1 or times[0] != 0
            or any(a >= b for a, b in zip(times, times[1:]))
            or any(abs(t - pts) > 1000 for t, (_, pts) in zip(times[1:], selected))):
        raise ValueError("Encoded track does not match phone samples")
    completion = {s: a for s, a, _ in rows}
    received = set(completion)
    observed = set(desktop)
    if any(a >= b for a, b in zip(desktop, desktop[1:])):
        raise ValueError("Observer clock repeated or reset")
    actions = {}
    for stamp, action in decisions:
        if stamp in actions or action not in ACTIONS:
            raise ValueError("Ambiguous relay decision timeline")
        actions[stamp] = action
        if stamp in received and action != "selected":
            raise ValueError("Received a picture the relay discarded")
    arrivals = [b[1] - a[1] for a, b in zip(rows, rows[1:])]
    source_stamps = sorted(observed | received | actions.keys())
    pauses = []
    for i, (a, b) in enumerate(zip(times, times[1:])):
        if b - a <= 250_000:
            continue
        gap = dict(start_us=a, length_us=b - a)
        if i == 0:
            gap["opening"] = True
        else:
            left, right = selected[i - 1][0], selected[i][0]
            start = bisect_right(source_stamps, left)
            end = bisect_right(source_stamps, right)
            inside = source_stamps[start:end - 1]
            gap["source_span_us"] = right - left
            gap["arrival_span_us"] = completion[right] - completion[left]
            gap["largest_observed_step_us"] = max(
                y - x for x, y in zip([left] + inside, inside + [right]))
            gap["between"] = dict(Counter(
                "unsampled" if s in received else actions.get(s, "untraced") for s in inside))
        pauses.append(gap)
    return dict(received=len(rows), sampled=len(selected),
                observed_matches=len(received & observed),
                relay_matches=len(received & actions.keys()),
                read_gaps=sum(d > 250_000 for d in arrivals),
                max_arrival_us=max(arrivals, default=0), pauses=pauses)


def manual_stop(rows, times, counters, desktop):
    """Check build 59's manual Stop boundary against admitted samples and MP4 PTS."""
    validate_samples(rows, counters, allow_heartbeat=True)
    summarize(rows, times, desktop, [])
    wall, stop, span = (counters[key] for key in ("wallUs", "stopSpanUs", "spanUs"))
    if (counters["encoded"] != len(times) or abs(times[-1] - span) > 1000
            or stop < 0 or wall < 0):
        raise ValueError("Expected a complete manual recording")
    selected = [(s, a, p) for s, a, p in rows if p >= 0]
    after = [(s, a, p) for s, a, p in selected if p > stop]
    if (len(after) != counters["tailFrames"]
            or max((p for _, _, p in selected if p <= stop), default=0) != stop
            or any(a > wall for _, a, p in selected if p <= stop)):
        raise ValueError("Stop counter does not match selected samples")
    if not after:
        return dict(gained_us=0, late_us=0, matched=0)
    # Use only arrivals known by Stop. The best recent offset gives an
    # upper bound even if the recorder discarded an older timing sample.
    offsets = [s - a for s, a, _ in rows if 33_333 < wall - a <= 3_500_000]
    if (not offsets or after[-1][0] > max(offsets) + wall - 33_333
            or after[-1][2] > wall or after[-1][1] >= wall + 1_000_000):
        raise ValueError("Recovered picture outside the Stop window")
    observed = set(desktop)
    return dict(gained_us=after[-1][2] - stop, late_us=max(0, after[-1][1] - wall),
                matched=sum(s in observed for s, _, _ in after))


def pressure_windows(rows, desktop, arrivals, pressure):
    """Bracket publication intervals by host PSI samples on the observer clock."""
    if len(desktop) != len(arrivals) or len(pressure) < 2:
        raise ValueError("Missing observer times or PSI samples")
    clock = [t for t, _ in pressure]
    if (any(a >= b for a, b in zip(arrivals, arrivals[1:]))
            or any(t1 >= t2 or v1 > v2 for (t1, v1), (t2, v2) in zip(pressure, pressure[1:]))):
        raise ValueError("Out-of-order observer or pressure sample")
    groups = {"long": [], "other": []}
    for i, (a, b) in enumerate(zip(desktop, desktop[1:])):
        if a < rows[0][0] or b > rows[-1][0]:
            continue
        left = bisect_right(clock, arrivals[i]) - 1
        right = bisect_left(clock, arrivals[i + 1])
        if left < 0 or right >= len(clock):
            continue
        stalled = pressure[right][1] - pressure[left][1]
        groups["long" if b - a > 250_000 else "other"].append(
            100 * stalled / (clock[right] - clock[left]))
    return {name: {"intervals": len(values), "median_full_percent": round(median(values), 2)}
            for name, values in groups.items() if values}


def verify(run, clips=None):
    counts = run["counters"]
    rows, times = run["rows"], run["times"]
    validate_samples(rows, counts)
    metrics = recording_exit.audit(run, missing_start=run["missing_start"])
    subscription = run["subscription"]
    action_counts = Counter(action for _, action in run["decisions"])
    if (not subscription["adaptive"] or subscription["sharing_enabled"]
            or run["confirmed"] != ("early" if subscription["guard_enabled"] else "standard")
            or run["zero_stamps"] not in (0, 1)
            or len(run["desktop"]) + run["zero_stamps"] != run["camera"][0]
            or any(action_counts[k] != subscription.get(k, 0) for k in ACTIONS)
            or not run["matched"]
            or run["matched"] != len(set(run["desktop"]) & {t for t, _ in run["decisions"]})):
        raise ValueError("Observer or subscription mismatch")
    if (len(times) < 2 or counts["encoded"] != len(times) or metrics["frames"] != len(times)
            or round(max(b - a for a, b in zip(times, times[1:])) / 1000, 2) != metrics["max_ms"]
            or abs(times[-1] - counts["spanUs"]) > 1000
            or recording_exit.long_gaps([(t, None) for t in times]) != run["gaps"]):
        raise ValueError("Media and probe disagree")
    if clips:
        name = "{runner}-{handset}-{take}.mp4".format(**run)
        if Path(name).name != name:
            raise ValueError("Expected a plain clip name")
        packets = recording_exit.verify_clip(run, clips / name)
        if [t for t, _ in packets] != times:
            raise ValueError("Packet times changed")
    pressure = {key: pressure_windows(rows, run["desktop"], run["observer_us"], values)
                for key, values in run.get("pressure", {}).items()}
    return dict(pressure=pressure, motion_qualified=metrics["changes"] > 0, record_to_exit_ms=metrics["tap_ms"],
                **summarize(rows, times, run["desktop"], run["decisions"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--clips", type=Path)
    mode.add_argument("--manual-stop", action="store_true", help="Verify manual Stop timing evidence")
    args = parser.parse_args()
    trials = json.loads(gzip.decompress(args.evidence.read_bytes()))
    if not trials:
        parser.error("Empty evidence")
    for trial in trials:
        if args.manual_stop:
            metrics = manual_stop(trial["rows"], trial["times"], trial["counters"], trial["desktop"])
            if trial["build"] >= 60 and abs(trial["final_us"] - 33_333) > 1000:
                raise ValueError("Unexpected MP4 final sample duration")
            print(trial["build"], trial["trial"], trial["phone"], json.dumps(metrics))
        else:
            print(trial["runner"], trial["handset"], trial["take"], json.dumps(verify(trial, args.clips)))
