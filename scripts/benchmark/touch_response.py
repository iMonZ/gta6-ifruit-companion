"""Measure Android ACTION_DOWN to the first confirmed desktop sample."""

import argparse
import csv
import gzip
import json
import math
from pathlib import Path
import re

import numpy as np

from analyze import stats
from ram_capture import session, WIDTH, TOP, BOTTOM


def marker(n):
    if n not in range(32):
        raise ValueError("Invalid touch sequence")
    return (
        0x6A39B45C ^ sum(((n & i).bit_count() % 2) << i for i in range(32))
    ) & 0xFFFFFFF


NAMES = {marker(n): n for n in range(32)}
GRID = (np.arange(32) + 0.5) / 32
WARP = np.arange(-8, 8.1, 0.5)[:, None] * (1 - (GRID * 2 - 1) ** 2)


def read_marker(strip):
    """Locate the band by contrast. Fit perspective without consulting the codebook."""
    if strip.shape != (130, 570, 3):
        raise ValueError("Wrong game strip")
    # A bright cyan rail runs down the left. A rose rail marks the right.
    r, g, _ = strip[45:124:3].mean(axis=0).T
    left = 95 + np.argmax((g - r)[95:212])
    right = 391 + np.argmax((r - g)[391:520])
    if (
        not 275 < right - left < 405
        or g[left] - r[left] < 12
        or r[right] - g[right] < 12
    ):
        return -1, 0
    # Text above the code lacks a sustained group of bright columns.
    green = strip[:, :, 1]
    interior = green[42:128:2, left + 17 : right - 12 : 3]
    contrast = interior.std(axis=1)
    y = 46 + 2 * np.convolve(contrast, np.ones(5), mode="valid").argmax()
    line = green[y - 3 : y + 4].mean(axis=0)
    # Edge positions follow the lean of the in-game phone.
    a = left - 8 + line[left - 8 : left + 9].argmax()
    b = right - 8 + strip[y - 3 : y + 4, right - 8 : right + 9, 0].mean(axis=0).argmax()
    positions = a + (b - a) * (0.026 + 0.948 * GRID)
    values = line[np.rint(positions + WARP).astype(int)]
    cuts = (values.min(axis=1) + values.max(axis=1)) / 2
    margins = np.abs(values - cuts[:, None]).min(axis=1)
    # A whole cell shift can produce sharp samples of the wrong bits.
    # Prefer the smallest correction unless contrast clearly improves.
    best = (margins - 2.5 * np.abs(WARP[:, 16])).argmax()
    bits = values[best] > cuts[best]
    return int.from_bytes(np.packbits(bits).tobytes(), "big"), round(
        float(margins[best]), 2
    )


def bounds(probes):
    # Linux /proc/uptime truncates each reading to centiseconds. The
    # read happened somewhere between sending and receiving the probe.
    if (
        not probes
        or any(not a <= b or not math.isfinite(b - a) or u % 10 for a, b, u in probes)
        or any(q[0] < p[1] for p, q in zip(probes, probes[1:]))
    ):
        raise ValueError("Invalid clock survey")
    low = max(u - b for a, b, u in probes)
    high = min(u + 10 - a for a, b, u in probes)
    if low > high:
        raise ValueError("Inconsistent clocks")
    return low, high


def responses(data):
    events = data["events"]
    if not 1 <= len(events) <= 31:
        raise ValueError("Require one to 31 touch events")
    previous = previous_frame = -1
    for n, (at, dispatch, draw, frame, bits) in enumerate(events, 1):
        if not (
            previous < at <= dispatch <= draw
            and previous_frame < frame
            and bits == marker(n)
        ):
            raise ValueError("Bad touch, draw or replay sequence")
        previous, previous_frame = draw, frame
    before, after = data["before"], data["after"]
    l1, h1 = bounds(before)
    l2, h2 = bounds(after)
    if h2 < l1 - 2 or h1 < l2 - 2:
        raise ValueError("Excessive clock drift")
    low, high = min(l1, l2), max(h1, h2)
    offset = (low + high) / 2
    if events[-1][2] > after[0][0] + high:
        raise ValueError("Touch outside capture")
    samples = data["samples"]
    matches = {}
    # For each transition remember the last legible sample of the
    # previous code. Rejected reads must widen the observation interval.
    previous_code = {}
    last = -1
    last_hit = -1
    prev_end = before[-1][1]
    rejected = 0
    for i, (a, b, symbol, contrast) in enumerate(samples):
        if not (prev_end <= a <= b <= after[0][0] and math.isfinite(contrast)):
            raise ValueError("Out of order sample")
        prev_end = b
        n = NAMES.get(symbol) if contrast >= 25 else None
        if n is None:
            rejected += 1
            continue
        if n < last or n > len(events):
            raise ValueError("Marker regressed or exceeded input count")
        if n and n != last:
            previous_code[n] = last_hit
        if last == n and last_hit == i - 1 and n not in matches:
            matches[n] = i - 1
        last = n
        last_hit = i
    if 0 not in matches or samples[matches[0] + 1][1] + high > events[0][0]:
        raise ValueError("No confirmed idle marker before first input")
    rows = []
    for n, (at, dispatch, draw, frame, bits) in enumerate(events, 1):
        row = dict(
            tap=n,
            dispatch_ms=dispatch - at,
            draw_ms=draw - at,
            response_ms="",
            capture_ms="",
            earliest_ms="",
            latest_ms="",
        )
        if n in matches:
            a, b, *_ = samples[matches[n]]
            if b + high + 2 < draw or (a + b) / 2 + offset < at:
                raise ValueError("Desktop preceded the draw")
            row.update(
                response_ms=round((a + b) / 2 + offset - at, 2),
                capture_ms=round(b - a, 2),
                # Include the entire adjacent grabs and clock envelope,
                # plus 2 ms for Android event/uptime conversion.
                earliest_ms=round(
                    max(0, samples[previous_code[n]][0] + low - at - 2), 2
                ),
                latest_ms=round(b + high - at + 2, 2),
            )
        rows.append(row)
    return rows, dict(
        samples=len(samples), rejected=rejected, clock_span_ms=round(high - low, 2)
    )


def extract(path, run):
    """Reduce a private recording to relative observations without retaining pixels."""
    raw = [s.split() for s in (path / "events").read_text().splitlines()]
    if (
        not raw
        or len(raw) % 2
        or any(len(line) != (5 if i % 2 == 0 else 6) for i, line in enumerate(raw))
    ):
        raise ValueError("Incomplete event log")
    events = []
    origin = int(raw[0][3]) // 10 * 10
    for i in range(len(raw) // 2):
        down, draw = raw[2 * i : 2 * i + 2]
        if (
            down[0] != "down"
            or draw[0] != "draw"
            or down[1:3] != draw[1:3]
            or down[1:3] != [str(run), str(i + 1)]
        ):
            raise ValueError("Expected a draw for every touch")
        events.append(
            [
                int(down[3]) - origin,
                int(down[4]) - origin,
                int(draw[4]) - origin,
                int(draw[5]) - int(raw[1][5]),
                int(draw[3]),
            ]
        )
    lines = [s.split() for s in (path / "time").read_text().splitlines()]
    if len(lines) <= 64 or any(len(row) != 4 for row in lines):
        raise ValueError("Malformed clock or sample")
    start = float(lines[0][1])

    def stamp(a):
        return round(float(a) - start, 3)

    def survey(rows):
        if len(rows) != 32 or any(x[0] != "clock" for x in rows):
            raise ValueError("Missing probes")
        return [[stamp(a), stamp(b), int(u) - origin] for k, a, b, u in rows]

    images = np.memmap(path / "strip.rgb", np.uint8, mode="r").reshape(
        -1, BOTTOM - TOP, WIDTH, 3
    )
    samples = []
    for n, (record, im) in enumerate(zip(lines[32:-32], images, strict=True)):
        k, i, a, b = record
        if k != "frame" or int(i) != n:
            raise ValueError("Wrong observation order")
        samples.append([stamp(a), stamp(b), *read_marker(im)])
    result = dict(
        events=events,
        before=survey(lines[:32]),
        after=survey(lines[-32:]),
        samples=samples,
    )
    responses(result)
    return result


def tables(data, dest):
    details = []
    summary = []
    for name, record in sorted(data.items()):
        if not re.fullmatch(r"(pengvin|vodka)-(fold7|redmagic)-[1-9][0-9]*", name):
            raise ValueError("Unknown trial")
        rows, quality = responses(record)
        details.extend(dict(trial=name, **r) for r in rows)
        elapsed = [r["response_ms"] for r in rows if r["response_ms"] != ""]
        summary.append(
            dict(
                trial=name,
                events=len(rows),
                matched=len(elapsed),
                **quality,
                **stats("response_ms", elapsed, (50, 95, 100)),
                **stats(
                    "earliest_ms",
                    [r["earliest_ms"] for r in rows if r["response_ms"] != ""],
                ),
                **stats(
                    "latest_ms",
                    [r["latest_ms"] for r in rows if r["response_ms"] != ""],
                ),
                **stats("dispatch_ms", [r["dispatch_ms"] for r in rows]),
                **stats("draw_ms", [r["draw_ms"] for r in rows]),
                **stats(
                    "capture_ms",
                    [r["capture_ms"] for r in rows if r["capture_ms"] != ""],
                ),
            )
        )
    if not summary:
        raise ValueError("No trials")
    for file, rows in [("runs", summary), ("events", details)]:
        with (dest / f"touch-{file}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--record", action="append", metavar="TRIAL=ID")
    args = parser.parse_args()
    if args.record:
        root = session() / "metrics"
        data = {}
        for spec in args.record:
            name, code = spec.split("=")
            if not re.fullmatch(r"[a-z0-9-]+", name) or name in data:
                parser.error("Invalid trial name")
            data[name] = extract(root / name, int(code))
        with args.archive.open("xb") as f:
            f.write(
                gzip.compress(
                    json.dumps(data, separators=(",", ":"), allow_nan=False).encode(),
                    mtime=0,
                )
            )
    else:
        with gzip.open(args.archive, "rt") as f:
            data = json.load(f)
    tables(data, args.destination)
