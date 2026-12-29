"""Measure movement of the game viewfinder during a controlled gyro replay.

A trial folder holds frames.csv (one row per delivered picture), JPEGs named
by arrival_us and a CSV schedule in the same monotonic microsecond clock.
Only the top square is game imagery. No device or network access is needed.
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np


def read_frame(path):
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape != (1024, 512):
        raise ValueError(f"Expected a 512 by 1024 stream frame at {path}")
    return image[:512]


def translation(before, after, *, top=24):
    if not 24 <= top < 488:
        raise ValueError("Invalid top edge")
    mask = np.zeros_like(before)
    mask[top:-24, 24:-24] = 255
    mask[162:350, 162:350] = 0  # Exclude the fixed focus brackets.
    points = cv2.goodFeaturesToTrack(before, 240, .003, 10, mask=mask)
    if points is None or len(points) < 30:
        raise ValueError("Too little detail for motion tracking")
    options = dict(winSize=(21, 21), maxLevel=2)
    moved, forward, _ = cv2.calcOpticalFlowPyrLK(before, after, points, None, **options)
    back, reverse, _ = cv2.calcOpticalFlowPyrLK(after, before, moved, None, **options)
    valid = (forward & reverse).ravel().astype(bool) & (np.linalg.norm(back - points, axis=2).ravel() < .6)
    vectors = (moved - points)[valid, 0, :]
    if len(vectors) < max(30, len(points) / 2):
        raise ValueError("Too few consistent tracks")
    motion = np.median(vectors, axis=0)
    if np.median(np.linalg.norm(vectors - motion, axis=1)) > 1.5:
        raise ValueError("Scene lacks a consistent translation")
    return motion, len(vectors)


def measure(folder, frames, trial, delay_us=50000):
    start = int(trial["start"]) + delay_us
    end = int(trial["end"]) + delay_us
    selected = [frame for frame in frames if start <= frame["arrival_us"] < end]
    if len(selected) < 10 or selected[0]["arrival_us"] - start > 150000 or end - selected[-1]["arrival_us"] > 150000:
        raise ValueError("Incomplete trial")
    if int(trial["route"]) <= 0 or any(row["route"] != int(trial["route"]) for row in selected):
        raise ValueError("Camera route changed")
    times = np.array([row["arrival_us"] for row in selected], dtype=np.int64)
    published = np.array([row["published_us"] for row in selected], dtype=np.int64)
    if published[0] <= 0 or min(np.diff(published)) <= 0:
        raise ValueError("Missing or repeated publication timestamp")
    gaps = np.diff(times)
    if min(gaps) <= 0 or max(gaps) > 150000:
        raise ValueError("Discontinuous delivery")
    previous = read_frame(folder / f"{times[0]}.jpg")
    steps, counts = [], []
    for t in times[1:]:
        current = read_frame(folder / f"{t}.jpg")
        shift, count = translation(previous, current)
        steps.append(shift)
        counts.append(count)
        previous = current
    drift = np.sum(steps, axis=0)
    travel = np.linalg.norm(steps, axis=1).sum()
    return dict(label=trial["label"], commands=int(trial["commands"]), late_ms=float(trial["late_ms"]),
                frames=len(times), max_gap_ms=round(max(gaps) / 1000, 3), min_tracks=min(counts),
                elapsed_ms=round((times[-1] - times[0]) / 1000, 3), path_px=round(float(travel), 4),
                dx_px=round(float(drift[0]), 4), dy_px=round(float(drift[1]), 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("schedule", type=Path)
    parser.add_argument("--delay-ms", type=int, default=50)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    with (args.folder / "frames.csv").open() as f:
        frames = [{k: int(row[k]) for k in ("arrival_us", "published_us", "route")} for row in csv.DictReader(f)]
    with args.schedule.open() as f:
        trials = list(csv.DictReader(f))
    if not trials or len({row["label"] for row in trials}) != len(trials):
        raise ValueError("Expected distinct trial labels")
    results = [measure(args.folder, frames, t, args.delay_ms * 1000) for t in trials]
    writer = csv.DictWriter(sys.stdout, results[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)


if __name__ == "__main__":
    main()
