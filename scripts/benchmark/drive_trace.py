"""Cross-check game speed against planar displacement in a local drive status CSV."""

import argparse
import csv
import gzip
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import median


@dataclass(frozen=True)
class Fix:
    time_ms: int
    rtt_ms: int
    speed: float | None
    ground: float | None


def speed(value, limit):
    if not value:
        return None
    v = float(value)
    return v if 0 <= v <= limit else None


def fixes(rows):
    """Collapse repeated status polls by inferred host sample time, preserving gaps."""
    prior_time = -1
    best = None
    for row in rows:
        t, rtt = int(row["t_ms"]), int(row["rtt_ms"])
        if t <= prior_time or rtt < 0:
            raise ValueError("expected increasing nonnegative poll times and nonnegative RTT")
        prior_time = t
        ttl = int(row["remaining_ms"] or 0)
        if row["vehicle"] != "1" or not 0 < ttl <= 3000 or rtt > 30:
            if best:
                yield best
                best = None
            yield None
            continue
        fix = Fix(t + ttl - 3000, rtt, speed(row["vehicle_mps"], 150),
                  speed(row["ground_mps"], 120))
        if best and abs(fix.time_ms - best.time_ms) <= 30:
            if rtt < best.rtt_ms:
                best = fix
        else:
            if best:
                yield best
            best = fix
    if best:
        yield best


def moving(fix_stream):
    """Compare aligned intervals only. Never substitute a missing vehicle speed."""
    previous = None
    for current in fix_stream:
        if (previous and current and 250 <= current.time_ms - previous.time_ms <= 1200
                and current.ground is not None and previous.speed is not None
                and current.speed is not None):
            mean = (previous.speed + current.speed) / 2
            if mean >= 3:
                yield current.time_ms, mean, current.ground
        previous = current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--intervals", action="store_true", help="print individual moving intervals")
    opts = parser.parse_args()
    opener = gzip.open if opts.trace.suffix == ".gz" else open
    with opener(opts.trace, "rt", newline="") as stream:
        pairs = list(moving(fixes(csv.DictReader(stream))))
    if not pairs:
        parser.error("no comparable moving intervals")
    if opts.intervals:
        print("end_ms,mean_vehicle_mps,ground_mps")
        for end, mean, ground in pairs:
            print(f"{end},{mean:.3f},{ground:.3f}")
        return
    errors = sorted(abs(v - g) for _, v, g in pairs)
    print(f"{len(pairs)} moving intervals, absolute difference (m/s) "
          f"median {median(errors):.3f}, p95 {errors[math.ceil(.95 * len(errors)) - 1]:.3f}, "
          f"max {errors[-1]:.3f}")


if __name__ == "__main__":
    main()
