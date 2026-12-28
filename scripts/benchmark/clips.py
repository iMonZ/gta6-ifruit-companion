"""Verify Camera Pro output and report packet cadence without uploading video."""
import csv
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path


def inspect_clip(streams, packets):
    if len(streams) != 1:
        raise ValueError("Expected a single silent video track")
    stream = streams[0]
    if (stream["codec_name"], stream["width"], stream["height"]) != ("h264", 512, 512):
        raise ValueError("Expected a square H.264 game viewfinder")
    if len(packets) < 2 or "K" not in packets[0]["flags"]:
        raise ValueError("Missing opening keyframe or following sample")
    pts = [float(p["pts_time"]) for p in packets]
    seconds = float(stream["duration"])
    gaps = sorted((b - a) * 1000 for a, b in zip(pts, pts[1:]))
    if (pts[0] != 0 or not all(math.isfinite(p) for p in pts) or gaps[0] <= 0
            or not math.isfinite(seconds) or seconds < pts[-1]):
        raise ValueError("Invalid video timestamps")
    return dict(frames=len(pts), seconds=seconds, fps=round(len(pts)/seconds, 2),
                median_ms=round(statistics.median(gaps), 2),
                p95_ms=round(gaps[math.ceil(.95 * len(gaps)) - 1], 2),
                max_ms=round(gaps[-1], 2), over250=sum(x > 250 for x in gaps))


def verify(path):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,width,height,duration:packet=pts_time,flags", "-of", "json", path]))
    metrics = inspect_clip(data["streams"], data["packets"])
    # Decode every frame. Retain the source time base for variable frame rate.
    output = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-i", path, "-enc_time_base", "demux",
        "-fps_mode", "passthrough", "-f", "framehash", "-"])
    if sum(not line.startswith(b"#") for line in output.splitlines() if line) != metrics["frames"]:
        raise ValueError("Decoded frame count differs from packet count")
    return dict(clip=Path(path).stem, **metrics)


if __name__ == "__main__":
    if not sys.argv[1:]:
        raise SystemExit("Usage: clips.py file.mp4 [more.mp4 ...]")
    writer = None
    for name in sys.argv[1:]:
        row = verify(name)
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
