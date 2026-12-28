"""Match a controlled UDP interruption to acknowledgments and observed game pictures."""

from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
import struct
import sys


def extract(folder):
    # Retain picture numbers instead of phone clocks or raw desktop captures.
    events = list(struct.iter_unpack(">qqqq", (folder / "timeline").read_bytes()))
    inputs = [s for _, k, s, _ in events if k == 7]
    counts = Counter(inputs)
    numbers = {s: i for i, s in enumerate(inputs, 1) if counts[s] == 1}
    phone = []
    for t, k, n, v in events:
        if k in (1, 2, 9, 10, 11, 12, 13, 14, 15, 16):
            phone.append((round((t - events[0][0]) / 1000), k, n, 0 if k == 2 else v))
        elif k in (7, 8):
            phone.append((round((t - events[0][0]) / 1000), k, numbers.get(n), 0))
    relay = []
    for row in (folder / "relay").read_text().splitlines():
        tag, t, k, n, v = row.split()
        if tag != "trace":
            raise ValueError("Expected numeric events")
        if not relay:
            origin = int(t)
        relay.append((round((int(t) - origin) / 1000), int(k), int(n), int(v)))
    meta = [line.split() for line in (folder / "time").read_text().splitlines()]
    first, last = (int(w) - int(t) for _, w, t in (r for r in meta if r[0] == "epoch"))
    if abs(first - last) >= 1_000_000:
        raise ValueError("Desktop wall clock discontinuity")

    def us(value):
        return round((float(value) * 1e6 + first - origin) / 1000)

    frames = [(us(a), us(b)) for _, _, a, b in (r for r in meta if r[0] == "frame")]
    matches = []
    for pair, symbol in zip(frames, (folder / "symbols").read_text().splitlines(), strict=True):
        value, contrast = symbol.split()
        matches.append((*pair, numbers.get(int(value)) if float(contrast) >= 25 else None))
    return dict(phone=phone, relay=relay, matches=matches)


def summarize(phone, relay, matches):
    control, = (n for t, k, n, v in phone if k == 9)
    switch, = (i for i, row in enumerate(phone) if row[1] == 14)
    if tuple(phone[switch][2:]) != (1, control) or control not in (0, 1):
        raise ValueError("Unexpected transport switch")
    if [n for t, k, n, v in phone if k == 12] != [36]:
        raise ValueError("Short write not exercised")
    if [n for t, k, n, v in phone if k == 1] != list(range(1, 86)):
        raise ValueError("Expected one interrupted UDP burst")
    zeros = [t for t, k, n, v in phone if k == 13 and n == 85]
    if not 1 <= len(zeros) <= 4 or zeros[-1] > phone[switch][0]:
        raise ValueError("Missing or inconsistent forced interruption")
    if [n for t, k, n, v in phone if k == 2] != list(range(1, 85)):
        raise ValueError("UDP send sequence changed")
    if not any(k == 6 and n == 36 and v == 204 for t, k, n, v in relay):
        raise ValueError("Picture 36 was not accepted")
    after = phone[switch + 1:]
    if not after or tuple(after[0][1:3]) != (8, 85):
        raise ValueError("Missing reliable still of interrupted picture")
    rejected = [i for i, row in enumerate(after) if row[1] == 16]
    if rejected:
        if control or len(rejected) != 1 or any(k == 15 for _, k, _, _ in after[:rejected[0]]):
            raise ValueError("Unexpected keyframe rejection")
        if [n for _, k, n, _ in after if k == 8][:2] != [85, 86]:
            raise ValueError("Missing replacement still")
    encoded = [(key, size) for t, k, key, size in after if k == 15]
    if not encoded or encoded[0][0] != 1:
        raise ValueError("Missing independent TCP restart")
    last_udp = max(t for t, k, n, v in relay if k == 6 and n > 0 and v == 204)
    responses = [(t, n) for t, k, n, v in relay if k == 8 and v == 204 and t > last_udp]
    stills = 2 if rejected else 1
    if (len(responses) <= stills or any(size != 2097152 for _, size in responses[:stills])
            or responses[stills][1] >= 2097152):
        raise ValueError("No still followed by accepted TCP video")
    still, video = responses[0][0], responses[stills][0]
    if responses[stills][1] not in [size for key, size in encoded if key == 1]:
        raise ValueError("First game reply does not match an independent picture")
    setup = [n for t, k, n, v in after if k == 10]
    if rejected and len(setup) != 1:
        raise ValueError("Missing cold restart after rejected sync")
    first = {}
    previous = None
    for a, b, n in matches:
        if b < a or (previous is not None and previous > a):
            raise ValueError("Invalid capture interval")
        previous = b
        if n is not None:
            first.setdefault(n, (a + b) / 2)
    udp = [t for n, t in first.items() if n < 85]
    tcp = [t for n, t in first.items() if n >= 85 + stills]
    if not udp or not tcp or max(udp) >= min(tcp):
        raise ValueError("Missing or disordered game observations")
    if 85 in first and not max(udp) < first[85] < min(tcp):
        raise ValueError("Still outside transition")
    window = [n for a, b, n in matches if max(udp) <= (a + b) / 2 <= min(tcp)]
    return dict(
        policy="reject" if rejected else "cold" if control else "reuse", attempts=len(zeros),
        wait_ms=(zeros[-1] - zeros[0]) / 1000,
        rebuild_ms=sum(setup), still_to_reply_ms=(video - still) / 1000,
        still_to_visible_ms=(min(tcp) - first[85]) / 1000 if 85 in first else None,
        last_udp_to_visible_ms=(min(tcp) - max(udp)) / 1000,
        unmatched=window.count(None),
        last_udp=max(n for n in first if n < 85),
        first_visible=min(n for n in first if n >= 85 + stills),
    )


def main(source, *paths):
    if paths:
        trials = {}
        for path in paths:
            name = path.name
            if not re.fullmatch(r"(pg|vod)-(fold7|redmagic)-[cvr][1-9][0-9]*", name) or name in trials:
                raise ValueError("Expected unique game-phone-trial names")
            trial = extract(path)
            policy = {"c": "cold", "v": "reuse", "r": "reject"}[name.split("-")[2][0]]
            if summarize(**trial)["policy"] != policy:
                raise ValueError("Trial label disagrees with instrumented mode")
            trials[name] = trial
        with gzip.GzipFile(source, "xb", mtime=0) as out:
            out.write(json.dumps(trials, separators=(",", ":")).encode())
    with gzip.open(source, "rt") as f:
        data = json.load(f)
    for i, (name, trial) in enumerate(data.items()):
        result = dict(trial=name, **summarize(**trial))
        if not i:
            writer = csv.DictWriter(sys.stdout, result, lineterminator="\n")
            writer.writeheader()
        writer.writerow(result)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
