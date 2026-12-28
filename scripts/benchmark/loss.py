"""Pair lab omissions with decoder feedback on a single relay clock."""

import csv
import sys
from pathlib import Path

from analyze import groups


def episodes(faults, replies):
    """Do not bridge another fault, session, or the end of the observation."""
    if len(faults) % 2 or any(
        marker != i % 2 or (i and seq <= faults[i - 1][0])
        for i, (seq, marker) in enumerate(faults)
    ):
        raise ValueError("Expected ordered picture and refresh omissions")
    missing = {seq for seq, _ in faults}
    events = []
    for _, _, stamp, _, status, seq, _ in replies:
        n = int(seq)
        if n in missing or (events and n <= events[-1][0]):
            raise ValueError("Unexpected or restarted UDP sequence")
        events.append((n, int(status), int(stamp)))
    for i in range(0, len(faults), 2):
        start, refresh = faults[i][0], faults[i + 1][0]
        low = faults[i - 1][0] if i else 0
        high = faults[i + 2][0] if i + 2 < len(faults) else float("inf")
        previous = [t for n, code, t in events if low < n < start and code == 204]
        following = [(n, code, t) for n, code, t in events if start < n < high]
        accepted = next(((n, t) for n, code, t in following if code == 204), None)
        rejected = [
            t
            for n, code, t in following
            if code == 205 and (not accepted or n < accepted[0])
        ]
        yield {
            "omitted": start,
            "omitted_key": refresh,
            "accepted": accepted[0] if accepted else "",
            "refresh_replies": len(rejected),
            "accept_gap_ms": accepted[1] - previous[-1]
            if previous and accepted
            else "",
            "negative_to_accept_ms": accepted[1] - rejected[0]
            if rejected and accepted
            else "",
        }


def main(root):
    writer = None
    for path in sorted(Path(root).glob("*/faults")):
        relay = groups(path.parent / "relay")
        if relay["tcp"]:
            raise ValueError("Loss experiment requires continuous UDP")
        faults = [
            tuple(map(int, line.split())) for line in path.read_text().splitlines()
        ]
        for event in episodes(faults, relay["udp"]):
            row = dict(trial=path.parent.name, **event)
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
    if writer is None:
        raise SystemExit("No loss experiments found")


if __name__ == "__main__":
    main(sys.argv[1])
