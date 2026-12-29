"""Correlate control_host.cjs samples with a second local JPEG observer."""
import argparse
import csv
import json
from pathlib import Path
import statistics


def correlate(samples, frames):
    first = {}
    last = None
    for frame in frames:
        route = int(frame["route"])
        if route != last:
            if route in first:
                raise ValueError("Route seen again after a change")
            first[route] = frame
            last = route
    if not samples or len(samples) % 2:
        raise ValueError("Expected complete command pairs")
    repeats = any(set(s) & {"repeatMs", "repeatUs", "backs"} for s in samples)
    rows = []
    for i, sample in enumerate(samples):
        opening = i % 2 == 0
        before, after = sample["before"], sample["after"]
        if (min(before, after) <= 0 or before == after or
                sample["action"] != ("open" if opening else "exit") or
                sample["timed"] != opening or after not in first or
                any(row["after"] == after for row in rows)):
            raise ValueError("Unexpected response route")
        if not opening and samples[i-1]["after"] != before:
            raise ValueError("Camera changed before exit")
        observer = first[after]
        # The first IFTS1 timestamp can be zero. A legacy observer without
        # marker presence cannot distinguish that frame from a portrait.
        publication = int(observer["published_us"])
        marker = str(observer.get("timed", int(publication > 0)))
        if (marker not in ("0", "1") or publication < 0 or (marker == "0" and publication) or
                (marker == "1") != opening):
            raise ValueError("Observer disagrees about camera")
        start = sample["start"]
        status, jpeg, arrival = sample["status"], sample["jpeg"], int(observer["arrival_us"])
        if min(status, jpeg, arrival) <= start or (i + 1 < len(samples) and
                                                 max(status, jpeg, arrival) >= samples[i+1]["start"]):
            raise ValueError("Missing or overlapping response")
        rows.append(dict(command=i+1, action=sample["action"], before=before, after=after,
                         start_us=start-samples[0]["start"], status_us=status-start,
                         jpeg_us=jpeg-start, observer_us=arrival-start))
        if repeats:
            row = rows[-1]
            row.update(repeat_ms="", repeat_us="", backs="")
            if opening:
                if set(sample) & {"repeatMs", "repeatUs", "backs"}:
                    raise ValueError("Unexpected repeat on open")
                continue
            planned, presses = sample.get("repeatMs"), sample.get("backs")
            if (type(planned) is not int or not 0 <= planned <= 150 or
                    type(presses) is not int or presses < 0):
                raise ValueError("Missing or invalid repeat counters")
            row.update(repeat_ms=planned, backs=presses)
            if "repeatUs" in sample:
                actual = sample["repeatUs"]
                if type(actual) is not int or not 0 <= actual < min(status, jpeg) - start:
                    raise ValueError("Repeat outside the original screen")
                row["repeat_us"] = actual
    return rows


def report(rows):
    for action in ["open", "exit"]:
        group = [r for r in rows if r["action"] == action]
        medians = [statistics.median(int(r[key]) for r in group)/1000
                   for key in ("status_us", "jpeg_us", "observer_us")]
        print(action, len(group), *medians)
        if action == "exit" and "repeat_us" in group[0]:
            sent = [r for r in group if r["repeat_us"] != ""]
            print("Repeated", len(sent), "skipped", len(group) - len(sent),
                  "with exactly one Back", sum(r["backs"] == 1 for r in sent))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commands", type=Path)
    parser.add_argument("observer", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.observer.open() as stream:
        rows = correlate([json.loads(s) for s in args.commands.read_text().splitlines()],
                         csv.DictReader(stream))
    with args.output.open("x", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report(rows)
