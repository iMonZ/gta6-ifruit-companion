"""Check all decoded frames against the 300-picture camera replay source.

The closest source thumbnail is an estimate. Nearby frames can look identical,
especially in low light. Use MP4 timestamps and recorder counts for cadence.
"""
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np

from clips import verify


def thumbnails(path):
    data = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", path,
        "-vf", "scale=32:32", "-enc_time_base", "demux", "-fps_mode", "passthrough",
        "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    return np.frombuffer(data, dtype=np.uint8).reshape(-1, 32 * 32 * 3)


def compare(source, movie):
    if len(source) != 300 or len(movie) < 2:
        raise ValueError("Expected 300 source pictures and at least two recorded pictures")
    # Compare the entire square, including the lower edge next to the magenta test panel.
    src = source.astype(np.float32)
    dst = movie.astype(np.float32)
    distance = (dst * dst).sum(axis=1)[:, None] + (src * src).sum(axis=1) - 2 * (dst @ src.T)
    best = distance.argmin(axis=1)
    error = np.abs(dst - src[best]).mean(axis=1)
    changes = np.abs(np.diff(dst, axis=0)).mean(axis=1)
    return dict(nearest_positions=len(set(best)), max_mean_error=round(float(error.max()), 2),
                visible_steps=int((changes >= 1).sum()))


def report(source, path):
    metrics = verify(path)
    decoded = thumbnails(path)
    if len(decoded) != metrics["frames"]:
        raise ValueError("Unexpected thumbnail count")
    return dict(**metrics, **compare(source, decoded))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("Usage: clip_motion.py input.mp4 recording.mp4 [more.mp4 ...]")
    reference = thumbnails(Path(sys.argv[1]))[:300]
    writer = None
    for name in sys.argv[2:]:
        row = report(reference, name)
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
