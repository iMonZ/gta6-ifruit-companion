"""Compare paired live camera recordings without assuming synchronized clocks."""
import argparse
import csv
import gzip
from itertools import pairwise
import json
import math
import statistics
import sys

from camera_ack import cadence


def increasing(values):
    return all(x < y for x, y in pairwise(values))


def describe(phone, source):
    """Keep playback cadence, camera motion and phone queue timing independent."""
    pts, queue = phone["pts"], phone["queue"]
    movie = cadence(pts)
    seconds = phone["seconds"]
    if (not 20 <= seconds <= 24 or pts[-1] > seconds * 1e6 + 1
            or len(queue) != len(pts) - 1 or phone["overflow"] != 0):
        raise ValueError("Incomplete or overflowing recording")
    published, admitted, requested = zip(*queue)
    if not all(increasing(t) for t in (published, admitted, requested)) or requested[0] <= 0:
        raise ValueError("Unordered queue")
    if not set(published).issubset(source):
        raise ValueError("Missing desktop picture")
    # The source and phone clocks have different origins. Compare each
    # admission to the fastest observed path within this clip only.
    delays = sorted(t - p for p, t in zip(published, admitted))
    extra = delays[math.ceil(.95 * len(delays)) - 1] - delays[0]
    differences = [abs(x - y) for x, y in zip(pts[1:], requested)]
    # Never align an out-of-tolerance movie gap with a source gap.
    # Queue statistics above have no dependency on MP4 timestamps.
    track = phone["track"]
    if [t for t, _, _ in track] != [t for t in pts if t >= 12_500_000][1:]:
        raise ValueError("Incorrect motion window")
    position = low = high = 0
    valid = 0
    for _, dx, points in track:
        if dx is None and points == 0:
            continue
        if points <= 0 or dx is None or not math.isfinite(dx):
            raise ValueError("Invalid optical flow")
        valid += 1
        position += dx
        low, high = min(low, position), max(high, position)
    if not valid or high == low or not 0 <= phone["motion"] < len(pts):
        raise ValueError("Missing pan evidence")
    return dict(device=phone["device"], commands=phone["commands"], samples=phone["samples"],
                seconds=seconds, frames=len(pts), gaps=movie["over250"], max_ms=movie["max_ms"],
                excess_ms=movie["excess250_ms"], changed=phone["motion"], tracked=valid,
                missed=len(track) - valid, span_px=round(high - low, 2),
                queue_extra_p95_ms=round(extra / 1000, 2), max_read_ms=round(phone["max_read_us"] / 1000, 2),
                pts_outliers=sum(delta > 100 for delta in differences), max_error_us=max(differences))


def compare(windows):
    if len(windows) != 8:
        raise ValueError("Expected four windows per game")
    phones = ["Fold7", "REDMAGIC"]
    for index, w in enumerate(windows):
        i = index % 4
        game = "PengVIn" if index < 4 else "Vodka"
        driver = phones[int((i >= 2) != (index >= 4))]
        mode = "shared" if (i in (1, 2)) != (index >= 4) else "default"
        key = game, i + 1, driver, "A" if i < 2 else "B", mode
        if tuple(w[k] for k in ("game", "trial", "driver", "order", "mode")) != key:
            raise ValueError("Incorrect game, motion schedule or policy")
        counts = w["sharing"]
        if (len(counts) != (2 if mode == "shared" else 0)
                or any(type(n) is not int or n <= 0 for n in counts)
                or len(w["paced"]) != 2 or min(w["paced"]) < 0):
            raise ValueError("Unconfirmed relay policy")
        yield from paired(w, sum(counts))


def paired(w, shared_inputs):
    game, driver, mode = w["game"], w["driver"], w["mode"]
    if sorted(p["device"] for p in w["phones"]) != ["Fold7", "REDMAGIC"]:
        raise ValueError("Expected both viewers")
    stamps, receipts, sizes = zip(*w["source"])
    if (len(stamps) < 2 or not increasing(stamps) or not increasing(receipts)
            or min(sizes) <= 0):
        raise ValueError("Invalid desktop observations")
    source = set(stamps)
    common = dict(game=game, trial=w["trial"], driver=driver, order=w["order"], mode=mode,
                  shared_inputs=shared_inputs, desktop_frames=len(source),
                  mean_bytes=round(statistics.mean(sizes)),
                  source_max_ms=round(max(b-a for a, b in pairwise(stamps)) / 1000, 2))
    for p in w["phones"]:
        expected = 743 if driver == "Fold7" else 796
        if p["samples"] != expected or not 0 <= p["commands"] <= expected or (
                (p["commands"] > 0) != (p["device"] == driver)):
            raise ValueError("Missing or competing motion commands")
        yield dict(common, **describe(p, source))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    with gzip.open(args.trace, "rt") as stream:
        rows = list(compare(json.load(stream)))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
