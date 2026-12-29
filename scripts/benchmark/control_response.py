"""Validate paired control/return-route traces recorded by build_control_probe.py."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics


def response(trial):
    """Measure one isolated tap. The host brackets the tap with route and mode checks."""
    before, after = trial["before"], trial["after"]
    action = trial["action"]
    if action not in ("open", "exit") or min(before, after) < 1 or before == after:
        raise ValueError("Missing change of route")
    # Earlier Vodka builds marked only viewfinder JPEGs. Status still carries a nonzero
    # generation on exit, but a zero JPEG tag proves only the end of camera.
    camera_only = trial.get("camera_only", False)
    if "returned_mode" in trial:
        modes = {"camera"} if action == "open" else {"hidden", "phone"}
        if trial["returned_mode"] not in modes:
            raise ValueError("Host did not confirm the requested camera transition")
    initial = 0 if camera_only and action == "open" else before
    picture = 0 if camera_only and action == "exit" else after
    previous = -1
    if "observer" in trial:
        timed, plain = trial["observer"]
        expected, unexpected = (timed, plain) if action == "open" else (plain, timed)
        if expected <= 0 or unexpected != 0:
            raise ValueError("Observer cannot confirm the expected picture type")
    events = {}
    for event, when, route, detail in trial["events"]:
        if when < previous:
            raise ValueError("Out-of-order events")
        previous = when
        if event in events or event not in ("down", "up", "status", "stage", "draw", "commit"):
            raise ValueError("Extra event or cancelled tap")
        expected = initial if event in ("down", "up") else picture
        if route != (after if event == "status" else expected):
            raise ValueError("Wrong route")
        events[event] = when, detail
    if len(events) != 6:
        raise ValueError("Incomplete tap")
    down, start = events["down"]
    up, release = events["up"]
    status, mode = events["status"]
    stage, first = events["stage"]
    draw, decoded = events["draw"]
    commit, drawn_route = events["commit"]
    if mode != int(action == "open") or drawn_route != picture:
        raise ValueError("Wrong camera or drawn route")
    # The desktop may confirm either a hidden phone or a portrait before
    # Android reports the next change. Only the first confirms a stow.
    if "stowed" in trial and "following_status" in trial:
        raise ValueError("Multiple statuses after return")
    if "stowed" in trial or "following_status" in trial:
        field, expected_mode = (("stowed", "hidden") if "stowed" in trial
                                else ("following_status", "phone"))
        event, when, route, detail = trial[field]
        if (camera_only or action != "exit" or trial.get("returned_mode") != expected_mode
                or event != "status" or when <= previous or route < 1
                or route in (before, after) or detail != 0):
            raise ValueError("Invalid status after return")
    elif not camera_only and trial.get("returned_mode") == "hidden":
        raise ValueError("Missing stow after return")
    # A newer decoded frame can replace the first staged picture before traversal.
    if not (0 <= start <= down <= up and start <= release <= up and
            up <= status and up <= first <= stage <= draw <= commit and first <= decoded <= draw):
        raise ValueError("Impossible event order")
    return dict(dispatch=down-start, up=up-start, status=status-start,
                decoded=decoded-start, draw=draw-start, commit=commit-start,
                decode_to_draw=draw-decoded, draw_to_commit=commit-draw)


def analyze(data):
    rows = []
    for window, trials in data.items():
        if not trials or len(trials) % 2:
            raise ValueError("Expected complete open/exit pairs")
        previous = last_event = None
        seen = set()
        for i, trial in enumerate(trials):
            if trial.get("camera_only", False) != trials[0].get("camera_only", False):
                raise ValueError("Inconsistent tagging")
            if trial["action"] != ("exit" if i % 2 else "open"):
                raise ValueError("Unexpected action")
            if i % 2 and previous["after"] != trial["before"]:
                raise ValueError("Camera route changed before exit")
            sample = response(trial)
            if trial["after"] in seen:
                raise ValueError("Reused response route")
            seen.add(trial["after"])
            following = trial.get("stowed", trial.get("following_status"))
            if following:
                if following[2] in seen:
                    raise ValueError("Reused follow-up route")
                seen.add(following[2])
            if last_event is not None and last_event >= trial["events"][0][3]:
                raise ValueError("Duplicate or overlapping taps")
            last_event = (following or trial["events"][-1])[1]
            action = trial["action"]
            if trial.get("camera_only", False) and action == "exit":
                action = "exit_untagged"
            rows.append(dict(window=window, tap=i+1, action=action, **sample))
            previous = trial
    if not rows:
        raise ValueError("No trials")
    return rows


def summary(rows):
    for window in sorted({row["window"] for row in rows}):
        for action in ("open", "exit", "exit_untagged"):
            group = [r for r in rows if r["window"] == window and r["action"] == action]
            if not group:
                continue
            result = dict(window=window, action=action, count=len(group))
            for field in list(group[0])[3:]:
                values = sorted(r[field] for r in group)
                result[field + "_median"] = statistics.median(values)
                result[field + "_p95"] = values[math.ceil(.95 * len(values)) - 1]
                result[field + "_max"] = values[-1]
            yield result


def write(path, rows):
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("events", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    events = analyze(json.loads(args.trace.read_text()))
    write(args.events, events)
    write(args.summary, list(summary(events)))
