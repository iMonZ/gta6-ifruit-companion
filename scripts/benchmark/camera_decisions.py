"""Attribute missing camera publications using anonymous desktop reports."""
import argparse
from collections import Counter
import csv
import gzip
from itertools import pairwise, permutations
import json
import sys

from camera_embedded import scheduled
from camera_share_live import paired


ACTIONS = ("paced", "replaced", "stale", "selected")


def match_reports(phones, reports):
    """Use only selection evidence, never stream order or phone clocks."""
    if len(phones) != 2 or len(reports) != 2:
        raise ValueError("Expected two secure streams")
    for r in reports:
        if (r["shared_inputs"] <= 0 or r["writes_at_least_80ms"] <= 0
                or r["max_write_us"] < 80_000 or r["socket_bytes"] <= 0):
            raise ValueError("Sharing or congestion not observed")
        if any(t <= 0 or kind not in ACTIONS for t, kind in r["events"]):
            raise ValueError("Invalid decision")
        if len(dict(r["events"])) != len(r["events"]):
            raise ValueError("Duplicate publication in relay trace")
    selected = [{t for t, kind in r["events"] if kind == "selected"} for r in reports]
    saved = [{t for t, _, _ in p["queue"]} for p in phones]
    matches = [order for order in permutations(range(2))
               if all(saved[i] <= selected[j] for i, j in enumerate(order))]
    if len(matches) != 1:
        raise ValueError("Cannot uniquely match both reports to recording queues")
    return [reports[j] for j in matches[0]]


def attribute(phone, report, source):
    """Use both timed endpoints. Withhold any gap touching a PTS outlier."""
    positions = {t: i for i, t in enumerate(source)}
    decisions = dict(report["events"])
    counts = Counter()
    covered = 0
    selected = 0
    for (a, b), (left, right) in zip(pairwise(phone["pts"][1:]), pairwise(phone["queue"])):
        if b - a <= 250_000 or abs(a - left[2]) > 100 or abs(b - right[2]) > 100:
            continue
        stamps = source[positions[left[0]] + 1:positions[right[0]]]
        inside = Counter(decisions.get(t, "unobserved") for t in stamps)
        counts.update(inside)
        covered += 1
        selected += inside["selected"] > 0
    return dict(stream_shared_inputs=report["shared_inputs"],
                writes_at_least_80ms=report["writes_at_least_80ms"],
                max_write_ms=round(report["max_write_us"] / 1000, 2),
                timed_gaps=covered, gaps_with_selected=selected,
                intermediate=sum(counts.values()),
                **{kind: counts[kind] for kind in (*ACTIONS, "unobserved")})


def analyze(windows):
    for w in scheduled(windows):
        if w["mode"] != "shared":
            raise ValueError("Expected sharing to be active")
        reports = match_reports(w["phones"], w["reports"])
        rows = list(paired(w, sum(r["shared_inputs"] for r in reports)))
        source = [t for t, _, _ in w["source"]]
        for row, phone, report in zip(rows, w["phones"], reports):
            yield dict(row, **attribute(phone, report, source))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        rows = list(analyze(json.load(stream)))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
