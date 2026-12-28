"""Measure post-window pauses of the UDP publisher on one relay clock."""

import csv
from pathlib import Path
import sys


def summarize(lines):
    holds, resumes, completed, replies = [], {}, {}, []
    for line in lines:
        kind, *row = line.split()
        if kind == "hold":
            holds.append(tuple(map(int, row)))
        elif kind == "resume":
            resumes[int(row[1])] = int(row[0])
        elif kind == "complete":
            completed[int(row[1])] = int(row[0]) / 1000
        elif kind == "udp":
            replies.append((int(row[5]), int(row[4]), int(row[2])))
        else:
            raise ValueError(f"Unexpected record {kind}")
    if len(holds) != 3 or len(resumes) != len(holds):
        raise ValueError("Incomplete pause trace")
    for i, (start, seq) in enumerate(holds):
        end = resumes[seq]
        deadline = holds[i + 1][0] if i + 1 < len(holds) else float("inf")
        pending = [n for n, t in completed.items() if n > seq and t < end]
        following = [
            (n, status, t) for n, status, t in replies if n > seq and t < deadline
        ]
        accepted = next(((n, t) for n, code, t in following if code == 204), None)
        yield dict(
            pause=i + 1,
            hold_ms=end - start,
            completed_before_resume=len(pending),
            skipped_complete=len(set(pending) - {n for n, _, _ in following}),
            refreshes=sum(code == 205 for _, code, _ in following),
            first_accepted_ms=accepted[1] - start if accepted else "",
            after_resume_ms=accepted[1] - end if accepted else "",
        )


def main(root):
    writer = None
    for path in sorted(Path(root).iterdir()):
        for event in summarize(path.read_text().splitlines()):
            row = dict(trial=path.name, **event)
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)


if __name__ == "__main__":
    main(sys.argv[1])
