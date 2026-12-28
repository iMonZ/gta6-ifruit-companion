"""Compare VISE callback intervals to local work, arrivals and host frame timing."""

import csv
import sys
from pathlib import Path

import numpy as np
from analyze import groups, stats


def script(ticks, receipts, frames):
    """Ticks and arrivals are in us, native host rows in ms. Keep clock domains explicit."""
    start, work, thread, cpu = ticks.T
    spacing = np.diff(start)
    if not len(spacing) or min(spacing) <= 0 or min(work) < 0:
        raise ValueError("Invalid script clock")
    slow = spacing > 50_000
    left = start[:-1][slow]
    right = start[1:][slow]
    # Include a packet at entry but never count one on the next boundary twice.
    arrivals = np.sort(receipts)
    delivered = np.searchsorted(arrivals, right) > np.searchsorted(arrivals, left)
    # Only compare cumulative thread counters across consecutive calls on that thread.
    valid = slow & (np.diff(thread) == 0) & (np.diff(cpu) >= 0) & (cpu[:-1] > 0)
    host_end, duration = frames[:, :2].T
    host_start = host_end - duration
    paired = sum(
        np.any(
            (duration > 50)
            & (
                np.minimum(host_end, b / 1000) - np.maximum(host_start, a / 1000)
                >= (b - a) / 2000
            )
        )
        for a, b in zip(left, right)
    )
    return dict(
        callbacks=len(start),
        **stats("interval_ms", spacing / 1000, (50, 95, 100)),
        **stats("callback_us", work, (50, 95, 100)),
        over50=int(slow.sum()),
        over100=int((spacing > 100_000).sum()),
        with_arrival=int(delivered.sum()),
        with_host_gap=int(paired),
        comparable_cpu=int(valid.sum()),
        **stats("slow_thread_ms", np.diff(cpu)[valid] / 1000, (50, 100)),
        **stats("slow_work_us", work[:-1][slow], (50, 100)),
    )


def summarize(path):
    frames = np.loadtxt(path / "hitch", ndmin=2)
    ticks = np.loadtxt(path / "ticks", dtype=np.int64, ndmin=2)
    startup = path.name in ("base", "fast")
    receipts = (
        [] if startup else [int(r[0]) for r in groups(path / "relay")["complete"]]
    )
    row = dict(trial=path.name, **script(ticks, receipts, frames))
    if startup:
        row["with_arrival"] = ""
    slow = frames[:, 1] > 50
    row.update(host_frames=len(frames), host_over50=int(slow.sum()))
    for i, name in enumerate(
        (
            "dt",
            "present",
            "gpu_wait",
            "prep",
            "pre_prep",
            "frame_wait",
            "pso_wait",
            "thin_wait",
            "heapfeed",
            "residency",
            "copies",
            "copyback",
        ),
        1,
    ):
        row.update(stats(name + "_ms", frames[:, i], (50, 95, 100)))
        row.update(stats("slow_" + name + "_ms", frames[slow, i], (50, 100)))
    return row


def main(root):
    rows = [summarize(path) for path in sorted(Path(root).glob("vod-*/"))]
    if not rows:
        rows = [summarize(Path(root) / name) for name in ("base", "fast")]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1])
