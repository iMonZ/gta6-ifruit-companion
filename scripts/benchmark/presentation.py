"""Summarize timing at Vodka's texture submission hook, in microseconds."""

import csv
from pathlib import Path
import sys

import numpy as np


def summarize(samples):
    recorded, selected = samples[:, 1], samples[:, 2]
    changed = selected[1:] != selected[:-1]
    result = dict(
        submits=len(samples),
        newer_at_submit=int(sum(selected > recorded)),
        changed_since_last_submit=int(sum(changed)),
    )
    for name, values in (
        ("record_to_prepare", samples[:, 3]),
        ("prepare", samples[:, 4]),
        ("changed_prepare", samples[1:, 4][changed]),
    ):
        for p in (50, 95):
            result[f"{name}_p{p}_us"] = (
                round(float(np.percentile(values, p)), 2) if len(values) else ""
            )
    return result


def main(roots):
    writer = None
    for root in roots:
        for path in sorted(Path(root).glob("vod-*/latches")):
            samples = np.loadtxt(path, dtype=np.int64, ndmin=2)
            row = {"trial": path.parent.name, **summarize(samples)}
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
    if writer is None:
        raise SystemExit("Expected Vodka trial directories containing latches")


if __name__ == "__main__":
    main(sys.argv[1:])
