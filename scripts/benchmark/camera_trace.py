"""Observe a native multipart stream on stdin. Keep timings only, never pictures."""
import argparse
import csv
import math
import re
import statistics
import sys
import time
from pathlib import Path


STAMP = re.compile(rb"\xff\xd8\xff\xef\x00\x10IFRT1:([0-9A-F]{8})\xff\xef\x00\x14IFTS1:([0-9A-F]{12})\xff")
FIELDS = ("arrival_us", "route", "published_us", "bytes")


def observe(body):
    # The native relay delimits each complete JPEG by its byte length. Do not
    # wait for the next part, which may arrive after a long idle interval.
    length = None
    while True:
        line = body.readline(4097)
        if not line and length is None:
            return
        if not line.endswith(b"\n") or len(line) > 4096:
            raise ValueError("Broken multipart header")
        if line.lower().startswith(b"content-length:"):
            if length is not None:
                raise ValueError("Duplicate part length")
            length = int(line.split(b":", 1)[1])
            if not 0 < length <= 512 * 1024:
                raise ValueError("Invalid picture length")
        elif length is not None and not line.strip():
            jpeg = body.read(length)
            arrival = time.monotonic_ns() // 1000
            if len(jpeg) != length:
                raise ValueError("Incomplete picture")
            marker = STAMP.match(jpeg)
            if marker:
                yield arrival, int(marker[1], 16), int(marker[2], 16), length
            length = None


def window(rows, start, end):
    """Summarize a single camera route between desktop monotonic timestamps."""
    selected = [r for r in rows if start <= int(r["arrival_us"]) < end]
    if len(selected) < 2 or len({int(r["route"]) for r in selected}) != 1:
        raise ValueError("Need at least two timed pictures from one camera route")
    stamps = [int(r["published_us"]) for r in selected]
    gaps = sorted(b - a for a, b in zip(stamps, stamps[1:]))
    if gaps[0] <= 0:
        raise ValueError("Publication clock repeated or reset")
    return dict(window_s=round((end - start) / 1e6, 3), observed=len(selected),
                host_mean_bytes=round(statistics.mean(int(r["bytes"]) for r in selected)),
                host_p95_ms=round(gaps[math.ceil(len(gaps) * .95) - 1] / 1000, 2),
                host_max_ms=round(gaps[-1] / 1000, 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--window", nargs=3, metavar=("TRACE", "START_US", "END_US"))
    args = parser.parse_args()
    output = csv.writer(sys.stdout, lineterminator="\n")
    if args.window:
        trace, start, end = args.window
        with Path(trace).open(newline="") as stream:
            result = window(csv.DictReader(stream), int(start), int(end))
        output.writerow(result.keys())
        output.writerow(result.values())
    else:
        output.writerow(FIELDS)
        for row in observe(sys.stdin.buffer):
            output.writerow(row)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
