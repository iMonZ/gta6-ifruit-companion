"""Break down Android projection callbacks for changed GPU pictures."""

import csv
from pathlib import Path
import sys

import numpy as np

from analyze import stats


def summarize(samples):
    # SurfaceTexture timestamps are producer-specific. Report the offset
    # separately, never use them to align the replay or host clock.
    producer, callback, start, latched, compared = samples.T
    if (
        np.any(callback > start)
        or np.any(start > latched)
        or np.any(latched > compared)
    ):
        raise ValueError("Invalid worker timestamps")
    offsets = (latched - producer) / 1000
    valid = (producer > 0) & (offsets >= 0) & (offsets < 1000)
    return dict(
        changed=len(start),
        # The deadline clock has 1 ms resolution. Leave a full ms of margin.
        starts_under_32ms=int(sum(np.diff(start) < 32000)),
        **stats("callback_to_start", (start - callback) / 1000),
        **stats("latch", (latched - start) / 1000),
        **stats("fit_and_compare", (compared - latched) / 1000),
        **stats("callback_to_compared", (compared - callback) / 1000),
        comparable_offsets=int(sum(valid)),
        **stats("producer_offset", offsets[valid]),
    )


def main(root):
    writer = None
    for path in sorted(Path(root).glob("*/schedule")):
        samples = np.loadtxt(path, ndmin=2, dtype=np.int64)
        row = dict(trial=path.parent.name, **summarize(samples))
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
    if writer is None:
        raise ValueError("No projection timestamps")


if __name__ == "__main__":
    main(sys.argv[1])
