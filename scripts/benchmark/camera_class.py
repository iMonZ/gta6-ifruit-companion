"""Compare paired camera traffic classes from anonymous socket, handoff and MP4 traces."""
import argparse
import csv
import gzip
import json
import math
import statistics
import sys

from camera_ack import observations


def validated(traces):
    # Two phones share each window. Never treat missing or reconnected
    # streams as independent samples or assume the requested DSCP took effect.
    cases = {}
    for trace in traces:
        trial, device = trace["trial"], trace["device"]
        if not isinstance(trial, int) or trial < 1 or not device or (trial, device) in cases:
            raise ValueError("Invalid or duplicated observation")
        if (trace["policy"], trace["dscp"]) not in (("base", 0), ("video", 32)):
            raise ValueError("Unexpected traffic class")
        if not 0 < trace["seconds"] < math.inf or not 0 <= trace["motion"] < len(trace["pts"]):
            raise ValueError("Invalid duration or thumbnail count")
        if trace["pts"][-1] > trace["seconds"] * 1e6 + 1:
            raise ValueError("Presentation after clip end")
        cases[trial, device] = trace
    devices = sorted({d for _, d in cases})
    if len(devices) != 2 or not cases or len(cases) % 4:
        raise ValueError("Expected two phones and pairs of trials")
    result = []
    for trial in range(1, len(cases) // 2 + 1):
        window = [cases.get((trial, device)) for device in devices]
        if None in window or len({(t["stop"], t["policy"]) for t in window}) != 1:
            raise ValueError("Incomplete or inconsistent recording pair")
        if trial % 2 == 0 and result[-1]["policy"] == window[0]["policy"]:
            raise ValueError("Adjacent pair needs both policies")
        result.extend(window)
    return result


def compare(traces):
    ordered = validated(traces)
    rows = []
    for stats, trace in zip(observations(ordered), ordered):
        rows.append(dict(stats, seconds=trace["seconds"], motion=trace["motion"]))
    for device in sorted({r["device"] for r in rows}):
        phone = [r for r in rows if r["device"] == device]
        for policy in ("base", "video"):
            data = [r for r in phone if r["policy"] == policy]

            def total(key):
                return sum(r[key] for r in data)

            def mean(key):
                return round(statistics.mean(r[key] for r in data), 2)

            yield dict(device=device, policy=policy, clips=len(data), frames=total("frames"),
                       fps=round(total("frames") / total("seconds"), 2),
                       gaps=total("over250"), worst_ms=max(r["max_ms"] for r in data),
                       excess250_pct=round(total("excess250_ms") / total("seconds") / 10, 2),
                       motion=total("motion"), mbps=mean("mbps"),
                       age_p50_ms=mean("age_p50_ms"), age_p95_ms=mean("age_p95_ms"),
                       age_over250_pct=mean("age_over250_pct"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="Gzipped JSON array of paired traces")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        results = list(compare(json.load(stream)))
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
