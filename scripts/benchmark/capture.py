"""Break down fitted video latency on the phone's elapsed clock."""

import csv
from pathlib import Path
import sys

import numpy as np

from analyze import stats


def split(lines, stamps):
    # The synchronous encoder submits one picture and waits for its PTS.
    # Use only intact triples, never pair records by their array position.
    inputs, outputs = {}, {}
    pending = None
    for line in lines:
        kind, *fields = line.split()
        if kind == "input":
            stamp, start, pts = map(int, fields)
            pending = (stamp, start, pts)
        elif kind == "output" and pending and int(fields[0]) == pending[2]:
            outputs[pending[2]] = int(fields[1])
        elif kind in ("udp", "tcp") and pending:
            stamp, start, pts = pending
            pending = None
            if pts in outputs and stamp in stamps:
                # Same last-completed-input convention as analyze.stages.
                inputs[stamp] = (int(fields[1]), start, outputs[pts])
    if not inputs:
        raise ValueError("No matched sender records")
    samples = np.array([(s, *row) for s, row in inputs.items()], dtype=np.int64)
    stamp, capture, start, output = samples.T
    if np.any(start < capture) or np.any(output < start):
        raise ValueError("Out-of-order sender timing")
    return dict(
        pictures=len(samples),
        **stats("replay_to_pump", capture - stamp),
        **stats("pump_to_encoder", start - capture),
        **stats("replay_to_encoder", start - stamp),
        **stats("encode", output - start),
        **stats("replay_to_output", output - stamp),
    )


def main(root):
    writer = None
    for path in sorted(Path(root).glob("*/codec")):
        age = np.loadtxt(path.parent / "age.csv", delimiter=",", ndmin=2)
        row = dict(
            trial=path.parent.name,
            **split(path.read_text().splitlines(), set(age[:, 1].astype(int))),
        )
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
    if writer is None:
        raise ValueError("No codec records")


if __name__ == "__main__":
    main(sys.argv[1])
