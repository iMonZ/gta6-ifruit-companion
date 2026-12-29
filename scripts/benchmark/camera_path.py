"""Compare one and two Wi-Fi viewers with the local stream and first-hop timing."""
import argparse
import csv
import gzip
from itertools import pairwise
import json
import math
import sys

from camera_ack import observations
from camera_age import timeline
from camera_overlap import overlap


def control(window):
    """Validate the concurrent desktop observer and map router replies into the clip."""
    stop = window["stop"]
    local = window["local"]
    if not local or local[0][1] > 0 or local[-1][1] < stop:
        raise ValueError("Local observer must bracket recording")
    if any(s > t for s, t in local) or any(
            x >= y or a >= b for (x, a), (y, b) in pairwise(local)):
        raise ValueError("Invalid local frame order")
    gaps = [b - a for (_, a), (_, b) in pairwise(local) if a < stop and b >= 0]
    if abs(window["offset_change"]) > 1000:
        raise ValueError("Host wall clock shifted during trial")
    probes = window["gateway"]
    # An early request may only return after recording begins. Check its
    # estimated send time so a slow first reply stays in the comparison.
    if (not probes or min(t - delay for _, t, delay in probes) > 0
            or probes[-1][1] < stop):
        raise ValueError("Gateway probes must bracket recording")
    # The network can deliver reply 3 before reply 2. Validate completeness
    # by sequence number, while retaining arrival order for the age lookup.
    sequences = {i for i, _, _ in probes}
    missing = max(sequences) - len(probes)
    if (min(sequences) != 1 or len(sequences) != len(probes)
            or any(rtt <= 0 for _, _, rtt in probes)
            or any(a > b for (_, a, _), (_, b, _) in pairwise(probes))):
        raise ValueError("Missing, duplicated or mistimed gateway replies")
    replies = [(t, rtt) for _, t, rtt in probes if 0 <= t < stop]
    if not replies:
        raise ValueError("Missing in-window gateway replies")
    delays = sorted(rtt for _, rtt in replies)
    return dict(local_gap_ms=round(max(gaps) / 1000, 3), missing=missing, replies=len(replies),
                slow=sum(rtt > 100_000 for rtt in delays),
                gateway_p95_ms=delays[math.ceil(.95 * len(delays)) - 1] / 1000,
                gateway_max_ms=delays[-1] / 1000), replies


def coincident(ages, replies, shift=0):
    """Use the last sample at or before receipt with an optional shift in 10 ms steps."""
    old, total = [0, 0], [0, 0]
    for t, rtt in replies:
        index = t // 10_000 + shift
        if 0 <= index < len(ages):
            slow = rtt > 100_000
            total[slow] += 1
            old[slow] += ages[index] > 250_000
    return dict(old_prompt=old[0], old_slow=old[1], prompt_samples=total[0], slow_samples=total[1])


def compare(windows, shift=0, *, sharing=False):
    # Each phone condition occupies each position in a block once. The
    # desktop controls between series have no phone sockets or decoder clock.
    series = ("Fold7", "both", "REDMAGIC", "REDMAGIC", "Fold7", "both",
              "both", "REDMAGIC", "Fold7")
    if sharing:
        plan = [("both", "default" if case == "A" else "shared") for case in "ABBABAAB"]
    else:
        plan = ([(case, "off") for case in series] + [("desktop", "desktop")] * 3
                + [(case, "default") for case in series])
    if len(windows) != len(plan):
        raise ValueError(f"Expected {len(plan)} recording windows")
    for index, ((condition, mode), window) in enumerate(zip(plan, windows), 1):
        stop, phones = window["stop"], window["phones"]
        expected = {"desktop": [], "both": ["Fold7", "REDMAGIC"]}.get(condition, [condition])
        if (window["trial"] != index or not 20_000_000 <= stop <= 26_000_000
                or sorted(p["device"] for p in phones) != expected):
            raise ValueError(f"Wrong viewers or trial window at {index}")
        stats, replies = control(window)
        paced = window["paced"]
        if (window["mode"] != mode or len(paced) != len(phones)
                or any(type(n) is not int or n < 0 for n in paced)
                or (mode == "off" and any(paced))):
            raise ValueError("Inconsistent relay pacing observations")
        common = dict(trial=index, mode=mode, condition=condition, paced=sum(paced), **stats)
        if sharing:
            counts = window["sharing"]
            if (len(counts) != (2 if mode == "shared" else 0)
                    or any(type(n) is not int or n <= 0 for n in counts)
                    or min(paced) <= 0 or any(p.get("mode") != mode for p in phones)):
                raise ValueError("Unconfirmed delivery policy")
            common["shared_inputs"] = sum(counts)
        if not phones:
            yield common
            continue
        streams = []
        for trace in phones:
            if (trace["trial"] != index or trace["stop"] != stop
                    or trace["policy"] != ("both" if len(phones) == 2 else "solo")):
                raise ValueError("Inconsistent phone window")
            if (not 0 < trace["motion"] < len(trace["pts"])
                    or not 0 < trace["seconds"] < math.inf
                    or trace["pts"][-1] > trace["seconds"] * 1e6 + 1):
                raise ValueError("Expected a moving clip with valid duration")
            streams.append(timeline(trace["handoffs"], trace["clocks"], 0, stop)[1])
        if len(streams) == 2:
            match = overlap(*streams)
            common.update(both_old=match["both_old"], independent=match["independent"])
        for row, trace, ages in zip(observations(phones), phones, streams):
            if sharing:
                row["motion"] = trace["motion"]
            yield dict(common, **row, seconds=trace["seconds"], **coincident(ages, replies, shift))


def summary(rows):
    """Count shared router replies once, then group phone metrics by viewer count."""
    def percent(count, total):
        return round(100 * count / total, 2) if total else None

    for mode in ("off", "desktop", "default", "shared"):
        subset = [row for row in rows if row["mode"] == mode]
        for condition in dict.fromkeys(row["condition"] for row in subset):
            matches = [row for row in subset if row["condition"] == condition]
            windows = {row["trial"]: row for row in matches}.values()
            replies = sum(row["replies"] for row in windows)
            slow = sum(row["slow"] for row in windows)
            shared = dict(mode=mode, condition=condition, trials=len(windows),
                          missing=sum(row["missing"] for row in windows),
                          replies=replies, slow=slow, slow_pct=percent(slow, replies),
                          worst_rtt_ms=max(r["gateway_max_ms"] for r in windows),
                          local_gap_ms=max(r["local_gap_ms"] for r in windows))
            if mode == "desktop":
                yield shared
                continue
            for device in sorted({row["device"] for row in matches}):
                group = [r for r in matches if r["device"] == device]

                def total(key):
                    return sum(r[key] for r in group)

                extra = {}
                if "motion" in group[0]:
                    extra = dict(motion=total("motion"), mbps=round(total("mbps") / len(group), 3),
                                 excess_pct=percent(total("excess250_ms"), total("seconds") * 1000))
                yield dict(shared, device=device, **extra,
                           age_p95_ms=round(total("age_p95_ms") / len(group), 2),
                           old_pct=round(total("age_over250_pct") / len(group), 2),
                           old_at_prompt_pct=percent(total("old_prompt"), total("prompt_samples")),
                           old_at_slow_pct=percent(total("old_slow"), total("slow_samples")),
                           frames=total("frames"), fps=round(total("frames") / total("seconds"), 2),
                           gaps=total("over250"), worst_gap_ms=max(r["max_ms"] for r in group))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="Gzipped JSON array of relative timings by trial")
    parser.add_argument("--sharing", action="store_true", help="Validate the paired viewer budget experiment")
    parser.add_argument("--summary", action="store_true", help="Combine repeat windows per phone and condition")
    parser.add_argument("--shift", type=int, choices=range(-40, 41, 10), default=0,
                        help="Shift the phone sample relative to router reply receipt in ms")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        results = list(compare(json.load(stream), args.shift // 10, sharing=args.sharing))
    if args.summary:
        results = list(summary(results))
    fields = dict.fromkeys(key for row in results for key in row)
    writer = csv.DictWriter(sys.stdout, fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
