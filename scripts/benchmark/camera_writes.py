"""Compare saved video gaps with timed relay selections and TCP writes."""
import argparse
from bisect import bisect_right
import gzip
import json
import math
from itertools import pairwise
from pathlib import Path

import record_timeline
import recording_exit


def relative_age(rows):
    """Held age above this window's shortest observed delay, never one-way latency."""
    arrivals = [a for _, a, _ in rows]
    if not arrivals or arrivals[-1] <= arrivals[0] or arrivals != sorted(arrivals):
        raise ValueError("No ordered arrival interval")
    baseline = min(a - s for s, a, _ in rows)
    ages = sorted(t - rows[bisect_right(arrivals, t)-1][0] - baseline
                  for t in range(arrivals[0], arrivals[-1], 10000))
    return dict(held_p95_us=ages[math.ceil(.95 * len(ages))-1],
                held_over250_pct=round(100 * (len(ages)-bisect_right(ages, 250000))/len(ages), 2))


def analyze(run):
    sub = run["subscription"]
    if sub["evicted"] or sub["writes_evicted"]:
        raise ValueError("Partial relay timeline")
    writes = []
    count = 0
    size = 0
    longest = 0
    for event in sub["slow_writes"]:
        start, duration, n = event["begin_us"], event["duration_us"], event["bytes"]
        if start < 0 or duration < 32000 or n < 0 or (writes and start < writes[-1][1]):
            raise ValueError("Invalid or overlapping socket writes")
        writes.append((start, start + duration))
        count += duration >= 80000
        size += n
        longest = max(longest, duration)
    if (count != sub["writes_at_least_80ms"] or size > sub["socket_bytes"]
            or longest != (sub["max_write_us"] if sub["max_write_us"] >= 32000 else 0)):
        raise ValueError("Socket summary disagrees with the recorded intervals")

    def overlap(a, b):
        return sum(max(0, min(b, end) - max(a, start)) for start, end in writes)

    first, final = run["rows"][0][0], run["rows"][-1][0]
    arrivals = []
    selected = {}
    last = -1
    for (stamp, action), (at, queued) in zip(run["decisions"], run["decision_us"], strict=True):
        if not 0 <= queued <= at:
            raise ValueError("Invalid queue timing")
        if first <= stamp <= final:
            arrivals.append(at - queued)
        # Other decisions can come from the concurrent reader.
        if action == "selected":
            if at < last or stamp in selected:
                raise ValueError("Out-of-order or duplicate selection")
            selected[stamp] = last = at
    if any(a >= b for a, b in pairwise(selected)):
        raise ValueError("Selections must advance the source timeline")
    if any(s not in selected for s, _, _ in run["rows"]):
        raise ValueError("Missing selection for received frame")

    # The first encoded frame was already on screen at Record.
    samples = [None] + [selected[s] for s, _, pts in run["rows"] if pts >= 0]
    pauses = []
    for (a, b), (left, right) in zip(pairwise(run["times"]), pairwise(samples), strict=True):
        if b - a > 250000:
            pauses.append(dict(start_us=a, duration_us=b-a,
                               selection_us=None if left is None else right-left,
                               overlap_us=None if left is None else overlap(left, right)))
    gaps = [(a, b) for a, b in pairwise(selected.values()) if b-a > 100000]
    arrivals.sort()
    return dict(**relative_age(run["rows"]), writes=len(writes),
                max_input_us=max((b - a for a, b in pairwise(arrivals)), default=0),
                writes_24b=sum(w["bytes"] == 24 for w in sub["slow_writes"]), writes_us=sum(b-a for a, b in writes),
                selection_gaps=len(gaps), selection_us=sum(b-a for a, b in gaps),
                blocked_gaps=sum(overlap(a, b) > 0 for a, b in gaps),
                overlap_us=sum(overlap(a, b) for a, b in gaps), pauses=pauses)


def check_live_batch(runs):
    """Compare one minute of the same pan commands per handset in each mode."""
    expected = {(phone, take) for phone in ("Fold7", "REDMAGIC") for take in (4, 5)}
    commands = {}
    if len(runs) != len(expected) or len({r["sha256"] for r in runs}) != len(expected):
        raise ValueError("Missing or repeated recording")
    for run in runs:
        phone, take = key = run["handset"], run["take"]
        if (key not in expected or run["runner"] != "Vodka" or run["chunked"] is not (take == 4)
                or run["confirmed"] != ("early" if phone == "REDMAGIC" else "standard")
                or run["replay_seconds"] != 60 or run["commands"] <= 0
                or commands.setdefault(phone, run["commands"]) != run["commands"]):
            raise ValueError("Unmatched Vodka recording conditions")
        expected.remove(key)


def replays(runs, clips=None):
    """Check opposite orders, independent local observer and all phone selections."""
    expected = {(phone, take): (phone == "Fold7") == (take in (1, 4))
                for phone in ("Fold7", "REDMAGIC") for take in range(1, 5)}
    if len(runs) != len(expected) or len({r["sha256"] for r in runs}) != len(expected):
        raise ValueError("Missing or repeated recording")
    sizes = [n for _, _, n in runs[0]["local"][:300]]
    for run in runs:
        key = run["handset"], run["take"]
        sub = run["subscription"]
        if (key not in expected or expected.pop(key) is not run["chunked"] or sub["sharing_enabled"]
                or not sub["adaptive"] or sub["guard_enabled"] != (key[0] == "REDMAGIC")):
            raise ValueError("Unexpected test order or stream policy")
        rows, times = run["rows"], run["times"]
        counts = run["counters"]
        record_timeline.validate_samples(rows, counts)
        # The observer has a separate replay origin. It verifies source
        # cadence but cannot match individual publications by timestamp.
        local = run["local"]
        if (len(local) < 300 or local[-1][0] < 20_000_000
                or any(t != i * 1000000 // 44 or t > a or n <= 0 for i, (t, a, n) in enumerate(local))
                or any(n != sizes[i % 300] for i, (_, _, n) in enumerate(local))
                or any(x[1] > y[1] for x, y in pairwise(local))):
            raise ValueError("Missing local 44 Hz replay or invalid timestamps")
        stamps = sorted(s for s, _ in run["decisions"])
        # The reader can still be running when the viewer disconnects.
        # Require the entire 44 Hz sequence through the last receipt.
        if any(s != 1 + i * 1000000 // 44 for i, s in enumerate(stamps) if s <= rows[-1][0]):
            raise ValueError("Incomplete phone replay input")
        report = record_timeline.summarize(rows, times, stamps, run["decisions"])
        media = run["media"]
        if (report["relay_matches"] != len(rows) or counts["encoded"] != len(times)
                or abs(times[-1] - counts["spanUs"]) > 1000
                or not 0 <= media["seconds"] * 1000000 - times[-1] <= 250000
                or media["frames"] != len(times) or media["changes"] <= 0 or media["seconds"] < 20
                or media["over250"] != len(report["pauses"])
                or media["max_ms"] != round(max(b - a for a, b in pairwise(times)) / 1000, 2)
                or media["excess250_ms"] != sum(d - 250000 for _, d, _ in run["gaps"]) / 1000
                or recording_exit.long_gaps([(t, None) for t in times]) != run["gaps"]):
            raise ValueError("Inconsistent recording or trace")
        if clips:
            path = clips / f"Replay-{key[0]}-{key[1]}.mp4"
            if [t for t, _ in recording_exit.verify_clip(run, path)] != times:
                raise ValueError("Changed packet times")
        yield dict(handset=key[0], take=key[1], chunked=run["chunked"],
                   media=media, max_local_us=max(y[1]-x[1] for x, y in pairwise(local)), **analyze(run))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--clips", type=Path)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    with gzip.open(args.evidence) as stream:
        runs = json.load(stream)
    if not runs:
        parser.error("Empty evidence")
    if args.replay:
        for result in replays(runs, args.clips):
            print(json.dumps(result))
        parser.exit()
    check_live_batch(runs)
    for trial in runs:
        report = record_timeline.verify(trial, args.clips)
        if not report["motion_qualified"] or report["relay_matches"] != len(trial["rows"]):
            raise ValueError("Incomplete relay matches or no measured motion")
        print(json.dumps(dict(runner=trial["runner"], handset=trial["handset"], take=trial["take"],
                              chunked=trial["chunked"], media=trial["media"], **analyze(trial))))
