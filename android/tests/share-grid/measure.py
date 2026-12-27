"""Read the test grid only. Requires Python, Pillow and NumPy.

Use --live with the game in a dedicated 1920x1080 Wayland output at 1x scale.
The crop is calibrated for the in-car phone view. No live images are written.
"""
import argparse
import io
from pathlib import Path
import subprocess
import time

import numpy as np
from PIL import Image


def timestamp(image, vodka):
    """Read the 32 bits inside the two colored borders. Drop low-contrast samples."""
    if image.size != (570, 240):
        raise ValueError("expected 570x240 grid crop")
    rgb = np.asarray(image.convert("RGB"))
    r, g, _ = rgb[80:190].mean(axis=0).T
    left, right = np.argmax(g - r), np.argmax(r - g)
    if not 140 <= right - left <= 410 or left < 6 or right + 6 >= image.width:
        return None

    green = rgb[:, left + 10:right - 10, 1]
    white = (green > 110).mean(axis=1)
    black = (green < (58 if vodka else 25)).mean(axis=1)
    rows = np.flatnonzero((white > .09) & (black > .19) & (np.arange(len(green)) > 50))
    if not len(rows):
        return None
    y = int(np.median(rows))
    if vodka:
        # Compensate for the VISE target's different aspect and game lighting.
        line = rgb[y - 4:y + 5].mean(axis=0)
        left += np.argmax(line[left - 6:left + 7, 1]) - 6
        right += np.argmax(line[right - 6:right + 7, 0]) - 6
        start = np.flatnonzero(line[left + 5:left + 22, 1] < 54)
        end = line[right - 5:right - 22:-1, 1]
        stop = np.flatnonzero((end < 54) | (end > 110))
        if not len(start) or not len(stop):
            return None
        lo, hi = left + 5 + start[0], right - 5 - stop[0]
        x = lo + (hi - lo + 1) * (np.arange(32) + .5) / 32 - .5
    else:
        x = left + (right - left) * (20.5 + 15 * np.arange(32)) / 506

    sample = rgb[y - 5:y + 6, x.round().astype(int), 1].mean(axis=0)
    threshold = 90 if vodka else 80
    if min(abs(sample - threshold)) < 25:
        return None
    return int.from_bytes(np.packbits(sample > threshold), "big")


def now():
    return time.monotonic_ns() / 1_000_000


def live(args):
    def clock():
        start = now()
        raw = subprocess.check_output(["adb", "-t", args.live, "shell", "cat", "/proc/uptime"])
        return start, now(), float(raw.split()[0]) * 1000

    clocks = [clock()]
    frames = []
    finish = now() + args.seconds * 1000
    while now() < finish:
        start = now()
        raw = subprocess.check_output(["grim", "-t", "ppm", "-g", "1020,290 570x240", "-"])
        end = now()
        with Image.open(io.BytesIO(raw)) as image:
            frames.append((start, end, timestamp(image, args.vodka)))
    clocks.extend([clock(), clock()])
    return clocks, frames


def replay(args):
    clocks, frames = [], []
    for line in (args.replay / "time").read_text().splitlines():
        kind, *values = line.split()
        if kind == "clock":
            clocks.append(tuple(map(float, values)))
        if kind == "frame":
            number, start, end = values
            with Image.open(args.replay / f"{int(number)}.ppm") as image:
                frames.append((float(start), float(end), timestamp(image, args.vodka)))
    return clocks, frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--live", metavar="ADB_TRANSPORT_ID")
    source.add_argument("--replay", type=Path, help="numbered PPM crops and clock/frame log")
    parser.add_argument("--vodka", action="store_true")
    parser.add_argument("--seconds", type=int, default=20, choices=range(1, 121), metavar="N")
    args = parser.parse_args()
    clocks, frames = live(args) if args.live else replay(args)
    rtt, offset = min((b - a, uptime - (a + b) / 2) for a, b, uptime in clocks)
    # Android elapsedRealtime milliseconds wrap at 32 bits on the stripe.
    ages = [((a + b) / 2 + offset - stamp + 2**31) % 2**32 - 2**31
            for a, b, stamp in frames if stamp is not None]
    if not ages:
        parser.error("no readable stamps, check phone position, lighting and crop")
    p50, p95 = np.percentile(ages, [50, 95])
    capture = np.median([b - a for a, b, _ in frames])
    print(f"Decoded {len(ages)}/{len(frames)}. Frame age p50 {p50:.1f} ms, p95 {p95:.1f} ms.")
    print(f"Fastest clock probe {rtt:.1f} ms, median desktop capture {capture:.1f} ms.")


if __name__ == "__main__":
    main()
