"""Extract matched 120 s camera replay windows from GridGauge logcat output."""

import argparse
import csv
import sys
from collections import defaultdict
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from statistics import median, quantiles
from typing import NamedTuple

PHONES = ("Fold7", "REDMAGIC")
RUNNERS = ("PengVIn", "Vodka")


class Reading(NamedTuple):
    offset_ms: int
    frames: int
    power_invalid: int
    charge_uAh: int
    current_uA: int
    temp_deciC: int


HEADER = ("runner", "sender", "phone", *Reading._fields)


def extract(lines, start_ms):
    # logcat -d snapshots overlap. Only identical readings may be coalesced.
    by_time = {}
    for line in lines:
        session, at, frames, invalid, charge, energy, current, temp = map(int, line.split())
        if start_ms <= at <= start_ms + 140_000:
            row = session, frames, invalid, charge, current, temp, energy
            if by_time.setdefault(at, row) != row:
                raise ValueError("conflicting readings")
    times = sorted(by_time)
    if not times or times[0] > start_ms + 5500 or len({row[0] for row in by_time.values()}) != 1:
        raise ValueError("missing or interrupted player")
    if by_time[times[0]][0] > start_ms or any(row[2] for row in by_time.values()):
        raise ValueError("player restarted or external power")
    selected = [t for t in times if t >= start_ms + 5000][:25]
    if len(selected) != 25:
        raise ValueError("short log")
    origin = by_time[selected[0]][1]
    rows = [Reading(t - start_ms, by_time[t][1] - origin, *by_time[t][2:6])
            for t in selected]
    measure(rows)
    return rows


def measure(rows):
    if (len(rows) != 25 or not 5000 <= rows[0].offset_ms <= 10500 or rows[0].frames != 0
            or not 120000 <= rows[-1].offset_ms - rows[0].offset_ms <= 121000):
        raise ValueError("wrong window")
    drops = []
    currents = []
    for row in rows:
        if row.power_invalid or row.charge_uAh <= 0:
            raise ValueError("external power, unknown state or missing charge")
        if -(2**31) < row.current_uA < 0:
            currents.append(-row.current_uA / 1000)
    for a, b in pairwise(rows):
        ms = b.offset_ms - a.offset_ms
        if not 5000 <= ms <= 5500 or not 22 * ms <= (b.frames - a.frames) * 1000 <= 26 * ms:
            raise ValueError("interrupted playback")
        if b.charge_uAh > a.charge_uAh:
            raise ValueError("charge counter increased")
        if a.charge_uAh > b.charge_uAh:
            drops.append((a.charge_uAh - b.charge_uAh) / 1000)
    seconds = (rows[-1].offset_ms - rows[0].offset_ms) / 1000
    complete = len(currents) == len(rows)
    q1, _, q3 = quantiles(currents, method="inclusive") if complete else (None,) * 3
    return dict(seconds=seconds, fps=rows[-1].frames / seconds, drops=len(drops),
                largest=max(drops, default=0), observed=sum(drops),
                charge_mAh=sum(drops) if len(drops) >= 2 else None,
                median_mA=median(currents) if complete else None, q1_mA=q1, q3_mA=q3)


def study(stream):
    reader = csv.reader(stream)
    if tuple(next(reader, ())) != HEADER:
        raise ValueError("wrong units or columns")
    groups = defaultdict(list)
    for runner, sender, phone, *values in reader:
        if len(values) != len(Reading._fields):
            raise ValueError("missing or extra sample columns")
        groups[runner, sender, phone].append(Reading(*map(int, values)))
    if set(groups) != {(r, s, p) for r in RUNNERS for s in PHONES for p in PHONES}:
        raise ValueError("incomplete or unexpected comparison")
    return {key: measure(rows) for key, rows in groups.items()}


def paired_changes(results):
    """Sharing minus local playback. Never substitute a flat counter for zero use."""
    def change(shared, local):
        if shared is None or local is None:
            return None
        return shared - local

    for runner in RUNNERS:
        for phone in PHONES:
            other, = (sender for sender in PHONES if sender != phone)
            shared = results[runner, phone, phone]
            local = results[runner, other, phone]
            yield runner, phone, {key: change(shared[key], local[key])
                                  for key in ("median_mA", "charge_mAh")}


def describe(result):
    return " ".join(f"{key}={value:.2f}" if value is not None else f"{key}=n/a"
                    for key, value in result.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(required=True, dest="mode")
    collect = cmd.add_parser("extract")
    collect.add_argument("runner", choices=RUNNERS)
    collect.add_argument("sender", choices=PHONES)
    collect.add_argument("phone", choices=PHONES)
    collect.add_argument("uptime_seconds", type=Decimal)
    collect.add_argument("log", type=Path)
    collect.add_argument("--header", action="store_true")
    cmd.add_parser("report").add_argument("csv", type=Path)
    args = parser.parse_args()
    if args.mode == "extract":
        with args.log.open() as log:
            rows = extract(log, int(args.uptime_seconds * 1000))
        out = csv.writer(sys.stdout, lineterminator="\n")
        if args.header:
            out.writerow(HEADER)
        for row in rows:
            out.writerow((args.runner, args.sender, args.phone, *row))
    else:
        with args.csv.open() as data:
            results = study(data)
        for (runner, sender, phone), result in results.items():
            print(runner, phone, "share" if sender == phone else "local", describe(result))
        for runner, phone, change in paired_changes(results):
            print(runner, phone, "sharing minus local", describe(change))


if __name__ == "__main__":
    main()
