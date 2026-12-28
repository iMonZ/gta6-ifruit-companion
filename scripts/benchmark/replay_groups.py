"""Summarize balanced repeat windows without pooling desktop samples."""

from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
from statistics import median
import sys

from startup import summarize


def summarize_groups(traces, plan, readouts):
    """Give every trial equal weight. Keep incomplete coverage visible."""
    windows = defaultdict(list)
    for row in readouts:
        if row["trial"] not in traces:
            raise ValueError("Frame-time sample has no corresponding trace")
        if row["frame_ms"]:
            windows[row["trial"]].append(float(row["frame_ms"]))

    groups = defaultdict(list)
    used = set()
    for row in plan:
        trial = row["trial"]
        if trial in used or trial not in traces:
            raise ValueError("Duplicate or unknown trial in plan")
        used.add(trial)
        trace = traces[trial]
        stats = summarize(**trace)
        if trace["control"]:
            raise ValueError("A repeat must use the same shipping startup policy")
        # Complete encrypted UDP pictures, before the game decides to accept them.
        # Timestamps are relative microseconds. Count H.264 payload only.
        bits = 8 * sum(size for t, kind, _, size in trace["relay"]
                       if kind == 5 and 1_000_000 <= t < 17_000_000)
        stats["mbit_s"] = bits / 16_000_000
        stats["readout_ms"] = median(windows[trial]) if windows[trial] else None
        groups[row["profile"], row["phone"]].append(stats)
    if not used or used != traces.keys():
        raise ValueError("Expected a nonempty plan covering every trace")

    for (profile, phone), trials in groups.items():
        result = dict(profile=profile, phone=phone, trials=len(trials))
        for key in ("sent", "accepted", "refreshes", "unanswered", "matched", "samples"):
            result[key] = sum(t[key] for t in trials)
        for key in ("to_observation_ms", "age_median_ms", "age_p95_ms",
                    "assembly_to_observation_median_ms", "assembly_to_observation_p95_ms",
                    "readout_ms", "mbit_s"):
            values = [t[key] for t in trials]
            result[key] = None if None in values else round(median(values), 3)
        yield result


def main(base):
    with gzip.open(base.with_suffix(".json.gz"), "rt") as f:
        traces = json.load(f)
    with base.with_suffix(".plan.csv").open() as plan, base.with_suffix(".hud.csv").open() as hud:
        rows = list(summarize_groups(traces, csv.DictReader(plan), csv.DictReader(hud)))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
