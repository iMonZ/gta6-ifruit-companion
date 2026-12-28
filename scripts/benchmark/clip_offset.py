"""Estimate a constant timing offset between two short Camera Pro movies."""
import argparse
import json
import subprocess

import numpy as np

from clips import inspect_clip


def read(path):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,width,height,duration:packet=pts_time,flags",
        "-of", "json", path]))
    stats = inspect_clip(info["streams"], info["packets"])
    if stats["frames"] > 2000:
        raise ValueError("Use short Camera Pro recordings (up to 2000 frames)")
    pts = np.array([float(row["pts_time"]) for row in info["packets"]]) * 1000
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", path,
        "-vf", "scale=32:32", "-pix_fmt", "gray", "-enc_time_base", "demux", "-fps_mode", "passthrough",
        "-frames:v", "2001", "-f", "rawvideo", "-"])
    pictures = np.frombuffer(raw, dtype=np.uint8).reshape(len(pts), 1024)
    return pts, pictures.astype(np.float64)


def match(a, b):
    """Mutual nearest neighbours within 2.5 s. Ignore ambiguous original pictures."""
    src, x = a
    dst, y = b
    # Bounded to 2000 pictures per track. Compute squared distances without
    # building a three-dimensional array of every pair of thumbnails.
    error = ((x*x).sum(1)[:, None] + (y*y).sum(1) - 2 * (x @ y.T)) / x.shape[1]
    error[np.abs(src[:, None] - dst) > 2500] = np.inf
    best = error.argmin(1)
    idx = np.arange(len(src))
    closest = error[idx, best]
    second = np.partition(error, 1, axis=1)[:, 1]
    ok = (error.argmin(0)[best] == idx) & (closest < 2) & (second > closest + 1)
    return src[ok] - dst[best[ok]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original")
    parser.add_argument("copy")
    args = parser.parse_args()
    offset = match(read(args.original), read(args.copy))
    if len(offset) < 10:
        parser.error("Fewer than ten distinct pairs. Cannot estimate an offset.")
    print("matches,p10_ms,p50_ms,p90_ms")
    print(len(offset), *np.percentile(offset, [10, 50, 90]).round(2), sep=",")
