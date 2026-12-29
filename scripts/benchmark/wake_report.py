"""Summarize first-tap trials while retaining misses and incomplete exits."""
import csv
from pathlib import Path
from statistics import median
import sys


def summarize(rows):
    groups = {}
    for row in rows:
        guard = int(row["guard_ms"])
        phase = "sweep" if int(row["trial"]) <= 12 else (
            "immediate" if int(row["delay_ms"]) == 0 else "delayed")
        groups.setdefault((guard, phase), []).append(row)
    for (guard, phase), group in groups.items():
        def times(key, relative=None):
            values = [int(r[key]) - (int(r[relative]) if relative else 0)
                      for r in group if r[key]]
            return round(median(values) / 1000, 2) if values else None

        yield dict(guard_ms=guard, phase=phase, attempts=len(group),
                   opened=sum(r["outcome"] in ("ok", "exit_timeout") for r in group),
                   exited=sum(r["outcome"] == "ok" for r in group),
                   preview_ms=times("first_us"), ready_ms=times("ready_us"),
                   preview_to_ready_ms=times("ready_us", "first_us"),
                   tap_ms=times("tap_us"), open_ms=times("open_jpeg_us"),
                   exit_ms=times("exit_jpeg_us"))


if __name__ == "__main__":
    with Path(sys.argv[1]).open() as file:
        results = list(summarize(csv.DictReader(file)))
    writer = csv.DictWriter(sys.stdout, fieldnames=results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
