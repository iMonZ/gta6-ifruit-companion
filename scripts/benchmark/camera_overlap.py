"""How often did the two simultaneous camera previews show old pictures together?"""
import argparse
import csv
import gzip
import json
import sys

from camera_age import timeline
from camera_class import POLICIES, validated


def overlap(a, b):
    if len(a) != len(b) or len(a) < 10:
        raise ValueError("Need matched windows of at least 100 ms")
    left, right = ([age > 250_000 for age in stream] for stream in (a, b))
    n = len(left)
    both = sum(x and y for x, y in zip(left, right))
    # Product of the two occupancy fractions is also mean overlap across
    # all circular shifts. Use the actual joint timeline for the comparison.
    independent = sum(left) * sum(right) / n**2
    shifted = []
    for lag in range(-4, 5):
        start, stop = max(0, -lag), min(n, n - lag)
        shifted.append(sum(left[i] and right[i + lag] for i in range(start, stop)) / (stop - start))
    return dict(samples=n, left_old=round(100 * sum(left) / n, 2),
                right_old=round(100 * sum(right) / n, 2),
                both_old=round(100 * both / n, 2), independent=round(100 * independent, 2),
                difference_pp=round(100 * (both / n - independent), 2),
                shifted_min=round(min(shifted) * 100, 2), shifted_max=round(max(shifted) * 100, 2))


def pairs(data, experiment):
    rows = validated(data, experiment=experiment)
    for a, b in zip(rows[::2], rows[1::2]):
        streams = [timeline(r["handoffs"], r["clocks"], 0, r["stop"])[1] for r in (a, b)]
        yield dict(experiment=experiment, trial=a["trial"], policy=a["policy"],
                   left=a["device"], right=b["device"], **overlap(*streams))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="Gzipped JSON array for a paired comparison")
    parser.add_argument("experiment", choices=POLICIES)
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        results = list(pairs(json.load(stream), args.experiment))
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
