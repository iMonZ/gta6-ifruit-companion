"""Check Record → Exit trials, optionally re-decoding the corresponding private MP4s."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

from clips import decoded, movement
from control_response import response


def long_gaps(packets):
    """Use microseconds to separate mid-clip gaps from a held final picture."""
    return [[a, b - a, i == len(packets) - 1]
            for i, ((a, _), (b, _)) in enumerate(zip(packets, packets[1:]), 1)
            if b - a > 250_000]


def summarize(run):
    result = audit(run)
    if not result["changes"]:
        raise ValueError("Short, mismatched or static recording")
    return result


def audit(run, *, missing_start=False):
    """By default require Record and Exit. A separate queue probe can time the
    recording independently when the phone log lost the initial touch pair.
    Preserve timing for rejected motion trials. summarize still rejects them."""

    if run["backs"] != 1 or len(run["red"]) != 2 or not all(.33 < x <= 1 for x in run["red"]):
        raise ValueError("Expected one Back and active recording before and after the pan")
    timed, plain = run["camera"]
    events = run["events"]
    hidden = run["mode"] == "hidden"
    taps = run.get("exit_taps", 1)
    initial = 0 if missing_start else 2
    if (type(taps) is not int or taps not in (1, 2)
            or len(events) != initial + 4 + 2 * taps + int(hidden)):
        raise ValueError("Incomplete recording or Exit tap trace")
    if timed <= 0 or plain != 0:
        raise ValueError("Incomplete camera observation or event trace")
    camera = run["route"]
    exit_down = events[initial]
    tap_ms = None
    if not missing_start:
        down, up = events[:2]
        if (down[0] != "down" or up[0] != "up" or down[2] != camera or up[2] != camera
                or exit_down[0] != "down" or not 0 <= down[3] <= down[1] <= up[1] < exit_down[3]
                or not down[3] <= up[3] <= up[1]):
            raise ValueError("Expected a Record tap followed by Exit on the same camera")
        tap_ms = exit_down[3] - down[3]
    events = events[initial:]
    if run["after"] != events[-1][2]:
        raise ValueError("Last route disagrees with the host")
    repeat = {}
    if taps == 2:
        # Require both releases on the original camera before any return event.
        # Measure the transition from the first tap to avoid crediting the retry.
        release, second, last = events[1:4]
        interval = second[3] - exit_down[3]
        if ([e[0] for e in (release, second, last)] != ["up", "down", "up"]
                or any(e[2] != camera for e in (release, second, last))
                or not 0 < interval < 350
                or not exit_down[3] <= release[3] < second[3] <= last[3] <= last[1]
                or not exit_down[1] <= release[1] <= second[1] <= last[1] <= events[4][1]
                or second[3] > second[1]):
            raise ValueError("Expected two quick Exit taps on the original camera")
        repeat["repeat_ms"] = interval
        events = events[:2] + events[4:]
    # The portrait can be gone already at the host's final status check.
    trial = dict(before=camera, after=run["portrait_route"], action="exit",
                 returned_mode=run["mode"], observer=run["portrait"], events=events[:6])
    if hidden:
        trial["stowed"] = events[-1]
    timing = response(trial)
    media = run["media"]
    duration_ms = run["counters"]["wallUs"] / 1000 if missing_start else tap_ms
    # A six-second replay should survive in the recording. Allow for start-up
    # and final frame duration without equating media timestamps to uptime.
    if (not math.isfinite(duration_ms) or duration_ms < 6000 or not math.isfinite(media["seconds"]) or
            abs(media["seconds"] * 1000 - duration_ms) > 1000 or
            not 0 <= media["changes"] < media["frames"]):
        raise ValueError("Short, mismatched or static recording")
    gaps = run["gaps"]
    end = 0
    for start, duration, final in gaps:
        if start < end or duration <= 250_000 or start + duration > round(media["seconds"] * 1e6):
            raise ValueError("Invalid gap on the media timeline")
        end = start + duration
    if (len(gaps) != media["over250"] or
            sum(duration - 250_000 for _, duration, _ in gaps) != round(media["excess250_ms"] * 1000)):
        raise ValueError("Missing or inconsistent gap measurements")
    return dict(runner=run["runner"], handset=run["handset"], take=run["take"],
                tap_ms=tap_ms, status_ms=timing["status"], decoded_ms=timing["decoded"],
                commit_ms=timing["commit"], desktop_max_ms=run["desktop_max_us"] / 1000,
                final_gaps=sum(final for _, _, final in gaps), **repeat, **media)


def verify_clip(run, path):
    with path.open("rb") as video:
        if hashlib.file_digest(video, "sha256").hexdigest() != run["sha256"]:
            raise ValueError("Clip digest does not match the handset export")
    metrics, packets = decoded(path)
    del metrics["clip"]
    metrics["changes"] = movement(path, metrics["frames"])
    if run["media"] != metrics or run["gaps"] != long_gaps(packets):
        raise ValueError("Decoded clip differs from the recorded measurements")
    return packets


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path)
    parser.add_argument("--clips", type=Path, help="directory with Runner-Handset-Take.mp4 files")
    args = parser.parse_args()
    runs = json.loads(args.trials.read_text())
    if not runs:
        parser.error("Expected at least one recording")
    rows = [summarize(run) for run in runs]
    if args.clips:
        for run in runs:
            name = "{runner}-{handset}-{take}.mp4".format(**run)
            if Path(name).name != name:
                parser.error("Expected a plain clip name")
            verify_clip(run, args.clips / name)
    columns = list(rows[0])
    if "repeat_ms" not in columns and any("repeat_ms" in row for row in rows):
        columns.append("repeat_ms")
    writer = csv.DictWriter(sys.stdout, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
