"""Convert one-share timing logs to relative numeric data for startup.py."""

import argparse
import gzip
import json
from pathlib import Path
import re
import struct

from startup import summarize


def read_trial(path):
    events = list(struct.iter_unpack(">qqqq", (path / "timeline").read_bytes()))
    relay = []
    for line in (path / "relay").read_text().splitlines():
        tag, *fields = line.split()
        if tag != "trace" or len(fields) != 4:
            raise ValueError("Expected a filtered relay trace")
        relay.append(tuple(map(int, fields)))
    if not relay or relay[0][1] != 8 or relay[0][3] != 204:
        raise ValueError("Start before the first acknowledged still")
    origin = relay[0][0]
    stills = [round((t - origin) / 1000) for t, k, _, code in relay if k == 8 and code == 204]
    control, = (n for _, k, n, _ in events if k == 9)
    setup, = (n for _, k, n, _ in events if k == 10)
    deferred = sum(k == 11 for _, k, _, _ in events)

    # A stop can interrupt an encode. Use only complete input/send pairs,
    # and stop at the last sequence assembled in the 17-second window.
    stamps = [n for _, k, n, _ in events if k == 7]
    sends = [(n, size) for _, k, n, size in events if k == 1]
    if (any((x[1] == 7) != (y[1] == 1) for x, y in zip(events, events[1:]))
            or not stamps or len(stamps) != len(sends) + int(events[-1][1] == 7)):
        raise ValueError("Cannot match encoder inputs to UDP sends")
    last = max(n for t, k, n, _ in relay if k == 5 and t - origin <= 17_000_000_000)
    if last > len(sends):
        raise ValueError("Sender trace ended early")

    def phone_ms(stamp):
        return (stamp - stamps[0] + 2**31) % 2**32 - 2**31

    jpeg = list(zip((phone_ms(n) for _, k, n, _ in events if k == 8), stills, strict=True))
    avc = [(n, phone_ms(x), size) for x, (n, size) in zip(stamps[:last], sends[:last], strict=True)]
    valid = {stamp for stamp, _ in jpeg} | {stamp for _, stamp, _ in avc}
    timing = [line.split() for line in (path / "time").read_text().splitlines()]
    start, end = (int(w) - int(m) for op, w, m in (r for r in timing if r[0] == "epoch"))

    def desktop_us(t):
        return round((float(t) * 1e6 + start - origin) / 1000)

    clocks = [(desktop_us(a), desktop_us(b), phone_ms(int(float(u))))
              for _, a, b, u in (r for r in timing if r[0] == "clock")]
    frames = [(desktop_us(a), desktop_us(b))
              for _, _, a, b in (r for r in timing if r[0] == "frame")]
    if not frames or frames[0][0] > 0 or frames[-1][0] < 17_000_000:
        raise ValueError("Desktop capture misses part of the measurement window")
    symbols = (path / "symbols").read_text().splitlines()
    if (path / "corrected").exists():
        revised = (path / "corrected").read_text().splitlines()
        symbols[:len(revised)] = revised
    observations = []
    for (a, b), line in zip(frames, symbols, strict=True):
        value, margin = line.split()
        stamp = phone_ms(int(value))
        observations.append((a, b, stamp if stamp in valid else None, round(float(margin), 3)))
    return dict(
        control=control, setup=setup, deferred=deferred, clocks=clocks, epoch_change_ns=end - start,
        jpeg=jpeg, avc=avc, relay=[(round((t - origin) / 1000), k, n, v)
                                  for t, k, n, v in relay if k in (5, 6) and 0 < n <= last],
        observations=observations,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("directories", nargs="+", type=Path)
    args = parser.parse_args()
    trials = {}
    for path in args.directories:
        name = path.name
        if not re.fullmatch(r"(pg|vod)-(fold7|redmagic)-[cv][1-9][0-9]*", name) or name in trials:
            parser.error(f"Expected a unique game-phone-policy name, got {name}")
        trial = read_trial(path)
        if trial["control"] != int("-c" in name):
            parser.error(f"Policy mismatch in {name}")
        summarize(**trial)
        trials[name] = trial
    with gzip.GzipFile(args.output, "xb", mtime=0) as out:
        out.write(json.dumps(trials, separators=(",", ":")).encode())
