"""Compare pressure on phone updates and packet arrival density per trial."""

import csv
from pathlib import Path
import sys

import numpy as np

from analyze import groups, stats


def peak(times, width=250):
    """Maximum packet count in any half-open interval of width microseconds."""
    ticks = np.sort(np.asarray(times, dtype=np.int64))
    if not len(ticks):
        return 0
    return int((np.searchsorted(ticks, ticks + width) - np.arange(len(ticks))).max())


def arrivals(relay):
    by_picture = {}
    expected = {
        seq: (int(size) + 1159) // 1160 for _, seq, _, size in relay["complete"]
    }
    for _, seq, fragment, _, kernel, _ in relay["packet"]:
        by_picture.setdefault(seq, []).append((int(fragment), int(kernel)))
    # Compare pictures large enough to be paced. These sessions have a
    # single UDP stream. Exclude missing, repeated or restarted fragments.
    candidates = [
        peak([time for _, time in parts])
        for seq, parts in by_picture.items()
        if len(parts) > 8
        and sorted(i for i, _ in parts) == list(range(expected.get(seq, 0)))
    ]
    return dict(
        large=len(candidates),
        **stats("packets_250us", candidates, (50, 95, 100)),
    )


def admission(samples):
    _, _, pending, submitted, enabled, wanted = samples.T
    if np.ptp(enabled) or not np.isin(samples[:, 4:], [0, 1]).all():
        raise ValueError("Inconsistent queue control")
    depth = pending + submitted
    return dict(
        enabled=int(enabled[0]),
        decisions=len(depth),
        two_or_more=int(sum(depth >= 2)),
        deferred=int(sum((enabled == 1) & (wanted == 0))),
        **stats("upload_depth", depth, (50, 95, 100)),
    )


def analyze(path):
    _, pauses, delay = np.loadtxt(path / "bursts", dtype=np.int64, ndmin=2).T
    starts = np.loadtxt(path / "schedule", dtype=np.int64, ndmin=2)[:, 2]
    spacing = np.diff(starts) / 1000
    if (spacing < 0).any() or (pauses < 0).any() or (delay < 0).any():
        raise ValueError("Invalid timing")
    row = dict(
        trial=path.name,
        pictures=len(delay),
        paced=int(sum(pauses > 0)),
        pauses=int(sum(pauses)),
        requested_ms=round(sum(delay) / 1e6, 2),
        under_30ms=int(sum(spacing < 30)),
        over_55ms=int(sum(spacing > 55)),
        **stats("spacing_ms", spacing, (5, 50, 95)),
        **arrivals(groups(path / "relay")),
    )
    if (path / "pulse").is_file():
        async_mode, elapsed = np.loadtxt(path / "pulse", dtype=np.int64, ndmin=2).T
        if np.ptp(async_mode) or np.any(elapsed < 0):
            raise ValueError("Mixed or invalid heartbeats")
        row.update(
            asynchronous=int(async_mode[0]),
            heartbeats=len(elapsed),
            **stats("heartbeat_ms", elapsed / 1000, (50, 95, 100)),
        )
    if path.name.startswith("vod-"):
        row.update(admission(np.loadtxt(path / "admission", dtype=np.int64, ndmin=2)))
        age = np.loadtxt(path / "age.csv", delimiter=",", ndmin=2)
        start = float(groups(path / "time")["frame"][0][1])
        row.update(
            **stats("after_20s_age", age[age[:, 5] >= start + 20000, 2], (50, 95, 100))
        )
    return row


def verify_hud(root):
    """Validate clipped PengVIn HUD readings against six-row reference glyphs."""
    templates = np.loadtxt(root / "templates").reshape(10, 42)
    for path in sorted(root.glob("pg-*/digits")):
        rows = np.loadtxt(path, dtype=int, ndmin=2)
        glyphs = rows[:, 1:].reshape(-1, 5, 42)
        error = abs(glyphs[:, :, None, :] - templates).mean(axis=3)
        digits = error.argmin(axis=2)
        best, second = np.sort(error, axis=2)[:, :, :2].transpose(2, 0, 1)
        valid = (best.max(axis=1) < 0.5) & ((second - best).min(axis=1) > 24)
        fps = 10 * digits[:, 0] + digits[:, 1]
        frame = 10 * digits[:, 2] + digits[:, 3] + digits[:, 4] / 10
        valid &= abs(fps * frame - 1000) < 50
        expected = sorted(zip(rows[valid, 0], fps[valid], frame[valid]))
        actual = np.loadtxt(path.parent / "hud.txt", ndmin=2)
        if not expected or not np.array_equal(expected, actual):
            raise ValueError(f"Inconsistent HUD readings in {path.parent.name}")


def main(root):
    if (Path(root) / "templates").exists():
        verify_hud(Path(root))
    rows = [analyze(path.parent) for path in sorted(Path(root).glob("*/bursts"))]
    if not rows:
        raise ValueError("No pacing traces")
    writer = csv.DictWriter(
        sys.stdout,
        fieldnames=list(dict.fromkeys(key for row in rows for key in row)),
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1])
