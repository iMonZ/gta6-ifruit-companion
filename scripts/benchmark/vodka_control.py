"""Match control_host.cjs to an isolated VISE control probe, in microseconds."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import statistics


def single(rows, kind, value, detail=None):
    matches = [r for r in rows if r[1] == kind and r[2] == value and (detail is None or r[3] == detail)]
    if len(matches) != 1:
        raise ValueError(f"Expected one event {kind} for {value}, got {len(matches)}")
    return matches[0][0]


def first(rows, kind, value):
    for row in rows:
        if row[1:3] == [kind, value]:
            return row
    raise ValueError(f"Missing event {kind} for {value}")


def analyze(commands, events):
    if not commands or len(commands) % 2:
        raise ValueError("Expected complete pairs")
    if any(len(r) != 5 or r[4] or not 1 <= r[1] <= 12 for r in events):
        raise ValueError("Malformed log or dropped events")
    events = sorted(events)
    result = []
    for i, cmd in enumerate(commands):
        opening = i % 2 == 0
        before, after = cmd["before"], cmd["after"]
        if (cmd["action"] != ("open" if opening else "exit") or cmd["timed"] != opening or
                min(before, after) <= 0 or before == after or
                (not opening and before != commands[i-1]["after"])):
            raise ValueError("Wrong route or action")
        received = single(events, 1 if opening else 2, before)
        switched = single(events, 6, after, int(opening))
        published = first(events, 12, after)[0]
        window = [r for r in events if received <= r[0] <= published]
        if sum(r[1] == 6 for r in window) != 1 or sum(r[1] in (1, 2) for r in window) != 1:
            raise ValueError("Competing inputs or screen changes")
        injected = single(window, 4, 13 if opening else 27, 1)
        hud = first(window, 5, int(opening))[0]
        read, _, _, ticket, _ = first(window, 9, after)
        copied = single(window, 7, after, ticket)
        submitted = single(window, 8, after, ticket)
        converted = first(window, 10, after)[0]
        encoded = first(window, 11, after)[0]
        if sum(r[1] == 10 and r[2] == after and r[0] < encoded for r in window) != 1:
            raise ValueError("Ambiguous first encoded picture")
        if not received <= injected <= hud <= switched <= copied <= submitted <= read <= converted <= encoded <= published:
            raise ValueError("Out-of-order transition")
        row = dict(command=i+1, action=cmd["action"], before=before, after=after,
                   input_us=injected-received, key_to_hud_us=hud-injected, confirm_us=switched-hud,
                   to_copy_us=copied-switched, submit_us=submitted-copied, readback_us=read-submitted,
                   convert_us=converted-read, encode_us=encoded-converted, publish_us=published-encoded,
                   total_us=published-received, desktop_us=cmd["jpeg"]-cmd["start"])
        if row["desktop_us"] <= 0:
            raise ValueError("Invalid desktop timing")
        result.append(row)
    return result


def report(rows):
    for action in ("open", "exit"):
        group = [row for row in rows if row["action"] == action]
        print(action, len(group), {k: round(statistics.median(int(r[k]) for r in group)/1000, 2)
                                   for k in rows[0] if k.endswith("_us")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commands", type=Path, help="Control JSONL or archived .json.gz trial")
    parser.add_argument("events", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if args.commands.suffix == ".gz" and args.events is None:
        with gzip.open(args.commands, "rt") as archive:
            for name, trial in json.load(archive).items():
                print(name)
                report(analyze(**trial))
        raise SystemExit
    if args.events is None or args.output is None:
        parser.error("Supply commands, events and a new output file for a live capture")
    with args.events.open() as stream:
        rows = analyze([json.loads(line) for line in args.commands.read_text().splitlines()],
                       [list(map(int, row)) for row in csv.reader(stream)])
    with args.output.open("x", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report(rows)
