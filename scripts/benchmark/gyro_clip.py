"""Match recorded Camera Pro frames to the exact pictures seen before Wi-Fi.

Inputs are a private observer folder, a handset queue CSV, and a verified
phone MP4. The queue CSV starts after the initial preview frame at PTS 0.
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2

from clips import decoded
from gyro_picture import read_frame, translation


def match(frames, samples, times):
    if not samples or len(times) != len(samples) + 1 or times[0] != 0:
        raise ValueError("Expected a preview frame and one frame per queue sample")
    index = {}
    for frame in frames:
        key = int(frame["route"]), int(frame["published_us"])
        if key[1] > 0:
            index[key] = int(frame["arrival_us"]) if key not in index else None
    route = int(samples[0]["route"])
    last = (0, 0, 0, 0)
    result = []
    for sample, pts in zip(samples, times[1:]):
        stamp = int(sample["published_us"])
        at = index.get((route, stamp))
        if route <= 0 or route != int(sample["route"]) or at is None:
            raise ValueError("Unmatched or ambiguous source picture")
        clock = at, stamp, int(sample["received_us"]), pts
        if any(b <= a for a, b in zip(last, clock)):
            raise ValueError("Non-increasing delivery or sample time")
        # Allow rounding differences from the handset's MP4 time base.
        if abs(pts - int(sample["pts_us"])) > 100:
            raise ValueError("Recorded PTS does not match the queue")
        result.append(clock)
        last = clock
    return result


def gaps(frames, pairs, route):
    """Find missing pictures without treating the untimed preview as an anchor."""
    observed = [f for f in frames if pairs[0][0] <= int(f["arrival_us"]) <= pairs[-1][0]]
    times = [int(f["published_us"]) for f in observed]
    if (any(int(f["route"]) != route for f in observed)
            or any(a >= b for a, b in zip(times, times[1:]))):
        raise ValueError("Observer changed route or lost publication timing")
    positions = {t: i for i, t in enumerate(times)}
    previous = None
    for i, (arrival, stamp, received, pts) in enumerate(pairs):
        begin = previous[3] if previous else 0
        if pts - begin > 250000:
            row = dict(frame=i, begin_ms=begin / 1000, interval_ms=(pts - begin) / 1000,
                       arrival_gap_ms=None, intermediate=None, max_source_gap_ms=None)
            if previous:
                window = times[positions[previous[1]]:positions[stamp] + 1]
                row.update(arrival_gap_ms=(received - previous[2]) / 1000,
                           intermediate=len(window) - 2,
                           max_source_gap_ms=max(b - a for a, b in zip(window, window[1:])) / 1000)
            yield row
        previous = (arrival, stamp, received, pts)


def measure(folder, clip, pairs, top, mark_untracked=False):
    video = cv2.VideoCapture(str(clip))
    try:
        if not video.read()[0]:
            raise ValueError("Missing preview")
        previous = None
        for arrival, stamp, received, pts in pairs:
            source = read_frame(folder / f"{arrival}.jpg")
            ok, frame = video.read()
            if not ok or frame.shape != (512, 512, 3):
                raise ValueError("Missing or invalid video frame")
            recorded = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if previous is not None:
                row = dict(published_us=stamp, received_us=received, pts_us=pts)
                for name, before, after in zip(("source", "clip"), previous, (source, recorded)):
                    try:
                        (x, y), tracks = translation(before, after, top=top)
                    except ValueError as error:
                        if not mark_untracked:
                            raise
                        print(f"{name} at {stamp} us: {error}", file=sys.stderr)
                        row[name + "_x"] = row[name + "_y"] = None
                        row[name + "_tracks"] = 0
                        continue
                    row[name + "_x"] = float(x)
                    row[name + "_y"] = float(y)
                    row[name + "_tracks"] = tracks
                yield row
            previous = source, recorded
        if video.read()[0]:
            raise ValueError("Unexpected extra video frame")
    finally:
        video.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("queue", type=Path)
    parser.add_argument("clip", type=Path)
    parser.add_argument("--gaps", action="store_true",
                        help="Report MP4 pauses over 250 ms and intervening source pictures")
    parser.add_argument("--top", type=int, default=24)
    parser.add_argument("--mark-untracked", action="store_true",
                        help="Keep failed steps with empty coordinates and zero tracks")
    args = parser.parse_args()
    if not 24 <= args.top < 488:
        parser.error("--top must be between 24 and 487")
    cv2.setNumThreads(1)
    _, packets = decoded(args.clip)
    with (args.folder / "frames.csv").open() as observer, args.queue.open() as queue:
        frames = list(csv.DictReader(observer))
        samples = list(csv.DictReader(queue))
        pairs = match(frames, samples, [t for t, _ in packets])
    if args.gaps:
        rows = list(gaps(frames, pairs, int(samples[0]["route"])))
        fields = ["frame", "begin_ms", "interval_ms", "arrival_gap_ms",
                  "intermediate", "max_source_gap_ms"]
        writer = csv.DictWriter(sys.stdout, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return
    rows = list(measure(args.folder, args.clip, pairs, args.top, args.mark_untracked))
    if not rows:
        raise ValueError("Expected at least two sampled pictures")
    writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
