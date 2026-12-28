"""Align Vodka frames, observed picture age and machine-wide CPU pressure."""

import csv
import sys
from pathlib import Path

import numpy as np
from analyze import stats


def windows(path):
    # Both endpoints pair the host wall clock and monotonic counter in ns.
    epoch = np.loadtxt(path / "epoch", dtype=np.int64)
    shift = np.mean(epoch[:, 0] - epoch[:, 1]) / 1e6
    pressure = np.loadtxt(path / "pressure", ndmin=2)
    ages = np.loadtxt(path / "age.csv", delimiter=",", ndmin=2)
    frames = np.loadtxt(path / "hitch", ndmin=2)
    times = pressure[:, 0]
    for second in range(0, 45, 5):
        start = times[0] + second * 1000
        end = start + 5000
        samples = pressure[(times >= start) & (times < end)]
        if len(samples) < 2:
            raise ValueError("Insufficient pressure samples")
        span = samples[-1, 0] - samples[0, 0]
        stalled = samples[-1, 8] - samples[0, 8]
        if span <= 0 or stalled < 0 or stalled > span * 1000:
            raise ValueError("Invalid PSI counter")
        observed = ages[(ages[:, 5] >= start) & (ages[:, 5] < end), 2]
        host = frames[(frames[:, 0] >= start + shift) & (frames[:, 0] < end + shift)]
        yield dict(
            trial=path.name,
            start_s=second,
            covered_ms=int(span),
            cpu_some_pct=round(stalled / (10 * span), 2),
            matched=len(observed),
            **stats("age_ms", observed),
            frames=len(host),
            over50=int((host[:, 1] > 50).sum()),
            **stats("host_ms", host[:, 1]),
            **stats("present_ms", host[:, 2]),
        )


if __name__ == "__main__":
    writer = None
    for directory in sorted(Path(sys.argv[1]).glob("vod-*/")):
        for row in windows(directory):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
