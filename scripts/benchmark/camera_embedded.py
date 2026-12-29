"""Audit packaged game relays with two concurrent Camera Pro recorders."""
import argparse
from bisect import bisect_left, bisect_right
import csv
import gzip
from itertools import pairwise
import json
import sys

from camera_share_live import paired


def gap_evidence(phone, peer, positions):
    """Count publications strictly inside each long playback interval.

    The initial preview lacks a source time. Only compare intervals fully
    covered by both recording queues. A peer can have a different clock.
    """
    other = [q[0] for q in peer["queue"]]
    inside = []
    seen = 0
    for (a, b), (left, right) in zip(pairwise(phone["pts"][1:]), pairwise(phone["queue"])):
        if b - a <= 250_000:
            continue
        start, end = left[0], right[0]
        if start < other[0] or end > other[-1]:
            continue
        inside.append(positions[end] - positions[start] - 1)
        seen += bisect_left(other, end) > bisect_right(other, start)
    return dict(covered_gaps=len(inside), min_intermediate=min(inside, default=""),
                max_intermediate=max(inside, default=""), gaps_with_peer_picture=seen)


def scheduled(windows):
    schedule = [
        ("PengVIn", 1, "Fold7", "A"),
        ("PengVIn", 2, "REDMAGIC", "B"),
        ("Vodka", 1, "REDMAGIC", "A"),
        ("Vodka", 2, "Fold7", "B"),
    ]
    if len(windows) != len(schedule):
        raise ValueError("Expected two embedded runs per game")
    for w, key in zip(windows, schedule):
        if tuple(w[k] for k in ("game", "trial", "driver", "order")) != key:
            raise ValueError("Unexpected embedded run or motion schedule")
        yield w


def analyze(windows):
    for w in scheduled(windows):
        if w["mode"] != "opt-in" or w["sharing"] is not None or w["paced"] is not None:
            raise ValueError("Embedded runs record configuration only")
        rows = list(paired(w, ""))
        if any(row["pts_outliers"] for row in rows):
            raise ValueError("Cannot align MP4 gaps with source pictures")
        positions = {t: i for i, (t, _, _) in enumerate(w["source"])}
        for i, row in enumerate(rows):
            yield dict(row, **gap_evidence(w["phones"][i], w["phones"][1 - i], positions))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        rows = list(analyze(json.load(stream)))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
