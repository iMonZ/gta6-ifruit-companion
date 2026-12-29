"""Compare paired camera delivery policies from anonymous socket, handoff and MP4 traces."""
import argparse
import csv
import gzip
import json
import math
import statistics
import sys

from camera_ack import observations


POLICIES = {"class": "video", "pacing": "pace", "radio": "lock", "guard": "guard", "pack": "zeros"}


def validated(traces, *, experiment="class"):
    # The guard and packing trials run on one handset at a time. All other windows are shared.
    # Check that the requested setting took effect on each subscription.
    cases = {}
    for trace in traces:
        trial, device = trace["trial"], trace["device"]
        if not isinstance(trial, int) or trial < 1 or not device or (trial, device) in cases:
            raise ValueError("Invalid or duplicated observation")
        if experiment == "pack":
            count, saved = trace["packed"], trace["saved"]
            if not (0 < trace["selected"] <= trace["input"] - trace["paced"]
                    and trace["paced"] >= 0 and trace["motion"] > 0):
                raise ValueError("Invalid camera counts or static clip")
            if trace["policy"] == "zeros":
                if not (0 < count <= trace["selected"] and 256 * count <= saved < 98304 * count):
                    raise ValueError("Missing or implausible packing statistics")
            elif trace["policy"] != "base" or count or saved:
                raise ValueError("Unexpected packing on baseline")
        elif experiment == "guard":
            expected = trace["policy"] == "guard"
            if trace["policy"] not in ("base", "guard") or trace.get("guard") is not expected:
                raise ValueError("Guard setting differs from the subscription")
            if (not 0 < trace["selected"] <= trace["input"] - trace["paced"]
                    or trace["paced"] < 0 or trace["motion"] == 0):
                raise ValueError("Invalid camera counts or static clip")
        elif experiment == "radio":
            expected = trace["policy"] == "lock"
            if trace["policy"] not in ("base", "lock") or trace.get("held") is not expected:
                raise ValueError("Incorrect Wi-Fi lock state")
            if trace.get("released") is not True:
                raise ValueError("Missing Wi-Fi lock release")
        elif experiment == "pacing":
            limits = (trace["policy"], trace.get("rate_limit"), trace.get("unsent_limit"))
            if limits not in (("base", -1, 0), ("pace", 768000, 4096)):
                raise ValueError("Unexpected kernel pacing limits")
        elif (trace["policy"], trace.get("dscp")) not in (("base", 0), ("video", 32)):
            raise ValueError("Unexpected traffic class")
        if not 0 < trace["seconds"] < math.inf or not 0 <= trace["motion"] < len(trace["pts"]):
            raise ValueError("Invalid duration or thumbnail count")
        if trace["pts"][-1] > trace["seconds"] * 1e6 + 1:
            raise ValueError("Presentation after clip end")
        cases[trial, device] = trace
    devices = sorted({d for _, d in cases})
    if len(devices) != 2 or not cases or len(cases) % 4:
        raise ValueError("Expected two phones and pairs of trials")
    if experiment in ("guard", "pack"):
        # One handset at a time. Trial numbers denote positions in each
        # phone's own four-take block, with opposite order on the other.
        if len(cases) % 8:
            raise ValueError(f"Incomplete {experiment} block")
        ordered = []
        for start in range(1, len(cases) // 2 + 1, 4):
            block = [cases.get((i, d)) for i in range(start, start + 4) for d in devices]
            if None in block:
                raise ValueError(f"Missing {experiment} trial")
            a, b = block[0]["policy"], block[1]["policy"]
            if a == b or [t["policy"] for t in block] != [a, b, b, a, b, a, a, b]:
                raise ValueError("Expected opposite ABBA and BAAB orders")
            ordered.extend(block)
        return ordered
    result = []
    for trial in range(1, len(cases) // 2 + 1):
        window = [cases.get((trial, device)) for device in devices]
        if None in window or len({(t["stop"], t["policy"]) for t in window}) != 1:
            raise ValueError("Incomplete or inconsistent recording pair")
        if trial % 2 == 0 and result[-1]["policy"] == window[0]["policy"]:
            raise ValueError("Adjacent pair needs both policies")
        result.extend(window)
    return result


def queue_stats(trace):
    samples = [r for r in trace["sockets"] if 0 <= r["arrival_us"] < trace["stop"]]
    if not samples or any(r["notsent"] < 0 or r["pacing_bps"] <= 0 for r in samples):
        raise ValueError("Missing packet pacing observations")
    unsent = sorted(r["notsent"] for r in samples)
    return dict(unsent_p95=unsent[math.ceil(0.95 * len(samples)) - 1],
                pacing_peak=max(r["pacing_bps"] for r in samples))


def compare(traces, *, experiment="class"):
    ordered = validated(traces, experiment=experiment)
    rows = []
    for stats, trace in zip(observations(ordered), ordered):
        if experiment == "pacing":
            stats.update(queue_stats(trace))
        if experiment == "pack":
            stats.update(packed=trace["packed"], saved=trace["saved"])
        rows.append(dict(stats, seconds=trace["seconds"], motion=trace["motion"]))
    for device in sorted({r["device"] for r in rows}):
        phone = [r for r in rows if r["device"] == device]
        for policy in ("base", POLICIES[experiment]):
            data = [r for r in phone if r["policy"] == policy]

            def total(key):
                return sum(r[key] for r in data)

            def mean(key):
                return round(statistics.mean(r[key] for r in data), 2)

            extra = {}
            if experiment == "pacing":
                extra = dict(queue_p95_bytes=mean("queue_p95"), unsent_p95_bytes=mean("unsent_p95"),
                             peak_pacing_bps=max(r["pacing_peak"] for r in data))
            if experiment == "pack":
                extra = dict(packed=total("packed"), saved_bytes=total("saved"))
            yield dict(device=device, policy=policy, clips=len(data), frames=total("frames"),
                       fps=round(total("frames") / total("seconds"), 2),
                       gaps=total("over250"), worst_ms=max(r["max_ms"] for r in data),
                       excess250_pct=round(total("excess250_ms") / total("seconds") / 10, 2),
                       motion=total("motion"), mbps=mean("mbps"),
                       age_p50_ms=mean("age_p50_ms"), age_p95_ms=mean("age_p95_ms"),
                       age_over250_pct=mean("age_over250_pct"), **extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="Gzipped JSON array of paired traces")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pacing", dest="experiment", action="store_const", const="pacing",
                      help="validate kernel rate and unsent byte limits")
    mode.add_argument("--radio", dest="experiment", action="store_const", const="radio",
                      help="validate Android Wi-Fi lock state and release")
    mode.add_argument("--guard", dest="experiment", action="store_const", const="guard",
                      help="validate separate pre-stall guard trials on each handset")
    mode.add_argument("--pack", dest="experiment", action="store_const", const="pack",
                      help="check negotiated zero runs and the paired control order")
    parser.set_defaults(experiment="class")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        results = list(compare(json.load(stream), experiment=args.experiment))
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
