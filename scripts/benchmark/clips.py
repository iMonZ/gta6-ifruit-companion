"""Verify Camera Pro output and report packet cadence without uploading video."""
import argparse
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
    if not all(math.isfinite(p) for p in pts):
        raise ValueError("Invalid video timestamps")
    # FFprobe reports PTS to the microsecond. Compare integer deltas so
    # exactly 250 ms never counts as a stall due to floating-point error.
    us = [round(t * 1_000_000) for t in pts]
    gaps_us = sorted(b - a for a, b in zip(us, us[1:]))
    gaps = [x / 1000 for x in gaps_us]
    if (pts[0] != 0 or gaps[0] <= 0
            or not math.isfinite(seconds) or seconds < pts[-1]):
        raise ValueError("Invalid video timestamps")
    return dict(frames=len(pts), seconds=seconds, fps=round(len(pts)/seconds, 2),
                median_ms=round(statistics.median(gaps), 2),
                p95_ms=round(gaps[math.ceil(.95 * len(gaps)) - 1], 2),
                max_ms=round(gaps[-1], 2), over250=sum(x > 250_000 for x in gaps_us),
                excess250_ms=sum(max(0, x - 250_000) for x in gaps_us) / 1000)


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


def motion_pairs(stream, frames):
    """Count changes larger than three grayscale levels in 32x32 thumbnails."""
    previous = None
    changes = 0
    for _ in range(frames):
        image = stream.read(1024)
        if len(image) != 1024:
            raise ValueError("Missing or incomplete thumbnail")
        if previous is not None:
            changes += sum(abs(a - b) for a, b in zip(previous, image)) > 3 * len(image)
        previous = image
    if stream.read(1):
        raise ValueError("Extra thumbnail data")
    return changes


def movement(path, frames):
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", path,
           "-vf", "scale=32:32", "-pix_fmt", "gray", "-enc_time_base", "demux",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as decoder:
        changes = motion_pairs(decoder.stdout, frames)
        if decoder.wait():
            raise ValueError("Could not decode thumbnails")
        return changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motion", action="store_true", help="also count changed thumbnail pairs")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    writer = None
    for name in args.files:
        row = verify(name)
        if args.motion:
            row["motion_pairs"] = movement(name, row["frames"])
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
