"""Summarize the published Camera Pro replay tables without private traces."""
import argparse
import csv
import statistics
import sys
from collections import Counter
from pathlib import Path


def load(prefix, name):
    with Path(f"{prefix}-{name}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def check(rows, columns, expected, name):
    keys = Counter(tuple(r[k] for k in columns) for r in rows)
    if keys != Counter(expected):
        raise ValueError(f"Incomplete or duplicated {name} trials")


def score(rows, field, duration):
    def holds(kind):
        values = [r[field + "path"] for r in rows if r["kind"] == kind]
        # Each order includes two holds. Never count missing travel as zero.
        return round(sum(map(float, values)) / 2, 2) if all(values) else ""

    result = {"cold_px": holds("cold"), "warm_px": holds("warm")}
    for rate in (150, 300):
        speeds = [-float(r[field + "dx"]) * int(r["value"]) * 1000 / rate / float(r[duration])
                  for r in rows if r["kind"] == "pan" and abs(int(r["value"])) == rate
                  and r[field + "dx"]]
        result[f"speed_{rate}"] = round(statistics.median(speeds), 2) if speeds else ""
        result[f"valid_{rate}"] = len(speeds)
    return result


def summarize(prefix, offset):
    delivery = load(prefix, "delivery")
    motion = [r for r in load(prefix, "motion") if int(r["offset_ms"]) == offset]
    source = load(prefix, "source")
    gaps = load(prefix, "gaps")
    matches = load(prefix, "match") if Path(f"{prefix}-match.csv").is_file() else None
    keys = ("game", "device", "order")
    orders = [tuple(r[k] for k in keys) for r in delivery]
    if not orders:
        raise ValueError("Empty delivery table")
    expected = [(g, d, o) for g, d in sorted({row[:2] for row in orders}) for o in "AB"]
    check(delivery, keys, expected, "delivery")
    if matches is not None:
        check(matches, keys, expected, "validation")
        queued = {key: int(r["frames"]) - 1 for key, r in zip(orders, delivery)}
        for r in matches:
            count = queued[tuple(r[k] for k in keys)]
            if int(r["queued"]) != count or not 0 <= int(r["outside_100us"]) <= count:
                raise ValueError("Frame validation disagrees with delivery")
    windows = [(kind, value) for kind in ("cold", "warm") for value in ("0", "1")]
    windows += [("pan", value) for value in ("150", "-150", "300", "-300")]
    for rows, name in [(motion, "motion"), (source, "source")]:
        check(rows, (*keys, "kind", "value"), [(*case, *w) for case in expected for w in windows], name)
    check(gaps, keys, [case for case, r in zip(orders, delivery)
                       for _ in range(int(r["over250"]))], "gap")
    for game, device in sorted({row[:2] for row in orders}):
        def select(rows):
            return [r for r in rows if (r["game"], r["device"]) == (game, device)]

        pair = select(delivery)
        common = dict(game=game, device=device, frames=sum(int(r["frames"]) for r in pair),
                      gaps=len(select(gaps)), max_ms=max(float(r["max_ms"]) for r in pair))
        common["outside_100us"] = (sum(int(r["outside_100us"]) for r in select(matches))
                                   if matches is not None else "")
        if offset == 100:  # Only the default offset was tracked on the full desktop timeline.
            yield dict(**common, timeline="desktop", **score(select(source), "", "elapsed_ms"))
        for label, field in [("selected", "source_"), ("video", "clip_")]:
            yield dict(**common, timeline=label, **score(select(motion), field, "span_ms"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", help="Table path without suffix, e.g. docs/camera-wifi")
    parser.add_argument("--offset", type=int, choices=(0, 100, 200), default=100)
    args = parser.parse_args()
    results = list(summarize(args.prefix, args.offset))
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
