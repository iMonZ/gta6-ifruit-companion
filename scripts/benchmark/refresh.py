"""Group consecutive UDP refresh replies from the in-game relay trace."""

import csv
from pathlib import Path
import sys


def episodes(lines):
    first = None
    for row in lines:
        kind, *fields = row.split()
        if kind not in ("tcp", "udp", "late"):
            continue
        if kind == "udp" and fields[4] == "205":
            if first is None:
                first = int(fields[2])
                count = 0
            count += 1
        elif first is not None:
            # A transport change or an error can end the UDP trace before
            # another acceptance. Never substitute the next session's ACK.
            accepted = kind == "udp" and fields[4] == "204"
            yield count, int(fields[2]) - first if accepted else ""
            first = None
    if first is not None:
        yield count, ""


def main(root):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["trial", "incident", "refresh_replies", "to_accept_ms"])
    for path in sorted(Path(root).glob("*/relay")):
        with path.open() as trace:
            for number, pair in enumerate(episodes(trace), 1):
                writer.writerow([path.parent.name, number, *pair])


if __name__ == "__main__":
    main(sys.argv[1])
