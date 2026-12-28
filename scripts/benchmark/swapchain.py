"""Reproduce the two-by-two Vodka presentation comparison from numeric traces."""

from collections import Counter
import csv
import gzip
import json
import re
import sys
from pathlib import Path
from statistics import mean

import numpy as np

from analyze import stats
from bitrate import queue
from stalls import script

PROFILES = {"ref": (0, 3), "host": (1, 3), "both": (1, 2), "swap": (0, 2)}
PHONES = {"f": "Fold7", "r": "REDMAGIC"}


def display_profile(lines, size=(3840, 2160)):
    """Return (buffer count, latency limit) for one game display in a single launch."""
    creating = re.compile(r"Creating swapchain \((\d+) x (\d+)\), BufferCount = (\d+)")
    latency = re.compile(
        r"Ensure maximum latency of (\d+) frames with KHR_present_wait"
    )
    pending = {}
    profiles = set()
    for line in lines:
        # Associate the two DXGI messages on their process and thread.
        # Proton also creates 64x64 surfaces, sometimes later than the game.
        prefix, marker, text = line.partition(
            ":info:vkd3d-proton:dxgi_vk_swap_chain_init"
        )
        if not marker:
            continue
        thread = tuple(prefix.split(":")[-2:])
        if match := creating.search(text):
            w, h, count = map(int, match.groups())
            if thread in pending:
                raise ValueError(
                    "Game swapchain was recreated before latency was logged"
                )
            if (w, h) == size:
                pending[thread] = count
        elif thread in pending and (match := latency.search(text)):
            profiles.add((pending.pop(thread), int(match[1])))
    if pending or len(profiles) != 1:
        raise ValueError("Missing or inconsistent game swapchain profile")
    return profiles.pop()


def measure(name, data):
    tag = re.fullmatch(r"vod-(ref|host|both|swap)([12])-([fr])-auto", name)
    digest, limit, depth, width, height, buffers = data["profile"]
    if (
        not tag
        or PROFILES[tag[1]] != (limit, depth)
        or not re.fullmatch("[0-9a-f]{64}", digest)
        or min(width, height, buffers) <= 0
    ):
        raise ValueError(f"{name}: wrong launch profile")
    span = data["duration_us"]
    if (
        span <= 0
        or data["tcp_pictures"]
        or not data["udp_pictures"]
        or not data["received"]
        or len(data["clock_us"]) != 6
    ):
        raise ValueError(f"{name}: incomplete UDP window")

    def table(key, columns, *, ordered=True):
        values = np.asarray(data[key], dtype=float)
        if (
            values.ndim != 2
            or values.shape[1] != columns
            or not np.isfinite(values).all()
            or (ordered and np.any(np.diff(values[:, 0]) < 0))
        ):
            raise ValueError(f"{name}: malformed {key}")
        return values

    seen = table("observed", 5)
    sample, stamp, age, capture, when = seen.T
    if (
        sample[0] < 0
        or sample[-1] >= data["samples"]
        or np.any(np.diff(sample) <= 0)
        or min(age) < 0
        or min(capture) < 0
        or min(when) < 0
        or max(when) > span
        or np.any(np.diff(when) <= 0)
    ):
        raise ValueError(f"{name}: invalid observations")
    pressure = table("pressure", 10)
    elapsed = np.ptp(pressure[:, 0])
    if (
        elapsed <= 0
        or np.any(np.diff(pressure[:, 2:], axis=0) < 0)
        or np.any(np.ptp(pressure[:, 4:], axis=0) > elapsed * 1000)
    ):
        raise ValueError(f"{name}: invalid pressure counters")

    # Times are relative to the first recorder traffic sample in microseconds.
    # Native frame intervals are already milliseconds. VISE ticks remain in us.
    frames = table("frames", 13)
    frames[:, 0] /= 1000
    # Match by datagram sequence, Android capture stamp and encoded length.
    # No handset clock estimate is used in this subtraction. A second upload
    # of the same stripe makes its on-screen provenance ambiguous.
    sent = table("sent", 4)
    received = table("received", 4, ordered=False)
    pictures = {tuple(row[:3]): row[3] for row in sent}
    if len(pictures) != len(sent) or len(set(received[:, 0])) != len(received):
        raise ValueError(f"{name}: duplicate upload identity")
    frequency = Counter(sent[:, 3])
    first = {}
    for replay, time in zip(stamp, when):
        first.setdefault(replay, time)
    delays = []
    for row in received:
        replay = pictures.get(tuple(row[:3]))
        if frequency[replay] == 1 and replay in first:
            delays.append((first[replay] - row[3]) / 1000)
    if not delays or min(delays) < 0:
        raise ValueError(f"{name}: invalid receipt or observation")
    gaps = script(table("ticks", 4), received[:, 3], frames)
    # Queries from separate buffers can resolve out of submission order.
    gpu = queue(table("gpu", 6, ordered=False))
    if not gpu["calibrated"]:
        raise ValueError(f"{name}: no valid GPU probe")
    return dict(
        trial=name,
        profile=tag[1],
        phone=PHONES[tag[3]],
        repeat=int(tag[2]),
        runner_limit=limit,
        proton_frames=depth,
        seconds=round(span / 1e6, 3),
        samples=data["samples"],
        matched=len(seen),
        distinct=len(first),
        first_seen=len(delays),
        **stats("relay_to_seen_ms", delays),
        coverage_pct=round(100 * len(seen) / data["samples"], 2),
        clock_min_ms=round(min(data["clock_us"]) / 1000, 2),
        **stats("age", age / 1000, (50, 95, 99, 100)),
        **stats("capture_ms", capture / 1000),
        over250=int(sum(age > 250000)),
        mbps=round(8 * (data["tls_bytes"] + data["udp_bytes"]) / span, 3),
        udp_pictures=data["udp_pictures"],
        refreshes=data["refreshes"],
        cpu_some_pct=round(np.ptp(pressure[:, 8]) / (elapsed * 10), 2),
        io_some_pct=round(np.ptp(pressure[:, 6]) / (elapsed * 10), 2),
        available_min_mib=int(min(pressure[:, 1]) / 1024),
        memory_full_ms=round(np.ptp(pressure[:, 5]) / 1000, 2),
        swap_in_pages=int(np.ptp(pressure[:, 2])),
        swap_out_pages=int(np.ptp(pressure[:, 3])),
        **gpu,
        **gaps,
        frames=len(frames),
        host_over50=int(sum(frames[:, 1] > 50)),
        **stats("frame_ms", frames[:, 1], (50, 95, 100)),
        **stats("present_ms", frames[:, 2], (50, 95, 100)),
        **stats("gpu_wait_ms", frames[:, 3]),
        **stats("prep_ms", frames[:, 4]),
    )


def contrasts(rows, metric):
    """Hold the other switch fixed. Give each repeat the same weight."""
    keys = {(profile, n) for profile in PROFILES for n in (1, 2)}
    if (
        len(rows) != len(keys)
        or len({r["phone"] for r in rows}) != 1
        or {(r["profile"], r["repeat"]) for r in rows} != keys
    ):
        raise ValueError("Expected two runs per setting on a single handset")
    values = {p: mean(r[metric] for r in rows if r["profile"] == p) for p in PROFILES}
    return {
        k: round(v, 3)
        for k, v in dict(
            runner_at_3=values["host"] - values["ref"],
            runner_at_2=values["both"] - values["swap"],
            proton_at_0=values["swap"] - values["ref"],
            proton_at_1=values["both"] - values["host"],
            both_vs_ref=values["both"] - values["ref"],
        ).items()
    }


def loading(profile, data):
    """Keep callback gaps separate from slow frames on the native render path."""
    events = np.array(data["ticks"], dtype=np.int64)
    frames = np.array(data["frames"], dtype=float)
    i = int(np.argmax(np.diff(events[:, 0])))
    left, right = events[i : i + 2, 0]
    inside = frames[(frames[:, 0] >= left) & (frames[:, 0] < right)]
    worst = frames[np.argmax(frames[:, 1])]
    frames[:, 0] /= 1000
    gaps = script(events, [], frames)
    return dict(
        profile=profile,
        callbacks=len(events),
        gaps_over50=gaps["over50"],
        with_host_gap=gaps["with_host_gap"],
        longest_gap_ms=(right - left) / 1000,
        gap_start_ms=left / 1000,
        prior_callback_us=events[i, 1],
        frames_in_gap=len(inside),
        max_frame_in_gap_ms=max(inside[:, 1]) if len(inside) else "",
        host_frames=len(frames),
        host_over50=int(sum(frames[:, 1] > 50)),
        slowest_frame_ms=worst[1],
        slowest_frame_present_ms=worst[2],
        slowest_frame_prep_ms=worst[4],
        slowest_frame_pre_prep_ms=worst[5],
    )


def main(source, destination):
    with gzip.open(source, "rt") as stream:
        data = json.load(stream)
    trials = data["trials"]
    starts = [loading(name, data["startup"][name]) for name in PROFILES]
    if len({(p[0], *p[3:]) for p in (t["profile"] for t in trials.values())}) != 1:
        raise ValueError("Runner or swapchain geometry changed")
    rows = [measure(name, trial) for name, trial in sorted(trials.items())]
    effects = []
    for phone in PHONES.values():
        subset = [r for r in rows if r["phone"] == phone]
        for metric in (
            "age_p50",
            "age_p95",
            "relay_to_seen_ms_p50",
            "relay_to_seen_ms_p95",
            "submit_to_copy_ms_p50",
            "frame_ms_p50",
            "frame_ms_p95",
            "cpu_some_pct",
        ):
            effects.append(
                dict(phone=phone, metric=metric, **contrasts(subset, metric))
            )
    for filename, records in (
        ("swapchain-runs.csv", rows),
        ("swapchain-effects.csv", effects),
        ("swapchain-loading.csv", starts),
    ):
        with (Path(destination) / filename).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, records[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check-log":
        with Path(sys.argv[2]).open(errors="replace") as lines:
            print(*display_profile(lines))
    else:
        main(*sys.argv[1:])
