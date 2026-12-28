"""Measure compression of Fold7 UDP picture spacing without clock synchronization.

Pass the extracted evidence directories of the earlier and USB-only runs.
"""

import csv
from pathlib import Path
import sys

from analyze import groups


def spacing(codec, relay):
    """Return pairs of intervals in microseconds, each on its own clock."""
    starts = {}
    for number, _, start, _ in codec["udp"]:
        seq = int(number)
        if seq in starts:
            raise ValueError("Repeated picture number, split the session first")
        starts[seq] = int(start)

    first = {}
    for _, number, _, _, kernel, _ in relay["packet"]:
        seq, arrival = int(number), int(kernel)
        if arrival <= 0:
            raise ValueError("Missing kernel timestamp")
        first[seq] = min(arrival, first.get(seq, arrival))

    matched = first.keys() & starts.keys()
    return [
        (starts[n] - starts[n - 1], first[n] - first[n - 1])
        for n in sorted(matched)
        if n - 1 in matched
    ]


def summarize(pairs):
    # Exclude pictures the application already sent close together.
    eligible = [gap for sent, gap in pairs if sent >= 20_000]
    bunched = sum(0 <= gap <= 10_000 for gap in eligible)
    return {
        "matched_pairs": len(pairs),
        "spaced_pairs": len(eligible),
        "reordered": sum(gap < 0 for gap in eligible),
        "bunched": bunched,
        "bunched_pct": round(100 * bunched / len(eligible), 3) if eligible else "",
    }


def main(roots):
    writer = None
    for root in roots:
        for path in sorted(Path(root).glob("*-f-udp")):
            pairs = spacing(groups(path / "codec"), groups(path / "relay"))
            if not pairs:
                raise ValueError(f"No matched UDP pairs in {path}")
            row = {"trial": path.name, **summarize(pairs)}
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
    if writer is None:
        raise SystemExit("Expected evidence directories containing Fold7 UDP trials")


if __name__ == "__main__":
    main(sys.argv[1:])
