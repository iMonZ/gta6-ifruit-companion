"""Decode benchmark timestamp stripes and match exact logged encoder inputs."""

import re
import sys

import numpy as np

from ram_capture import BOTTOM, FRAME_BYTES, TOP, WIDTH, session


def decode(color):
    im = color[:, :, 1]
    red, g, _ = color[80 - TOP : 170 - TOP].mean(axis=0).T
    left = (g - red)[:185].argmax()
    right = 395 + (red - g)[395:510].argmax()
    if left < 7 or not 300 < right - left < 400:
        return
    # Find the dark leader in the upper half of the test player.
    dark = im[70 - TOP : 179 - TOP, left + 16 : left + 41].mean(axis=1)
    mid = dark.min()
    band = np.flatnonzero(dark < mid + 26)
    if len(band) < 8:
        return
    y = round(np.median(band)) + 70 - TOP
    line = im[y - 4 : y + 5].mean(axis=0)
    left_edge = left - 7 + line[left - 7 : left + 8].argmax()
    right_edge = (
        right - 7 + color[y - 4 : y + 5, right - 7 : right + 8, 0].mean(axis=0).argmax()
    )
    grid = (np.arange(32) + 0.5) / 32
    x = left_edge + (right_edge - left_edge) * (0.027 + 0.946 * grid)
    idx = np.round(
        x + np.arange(-5, 5.1, 0.5)[:, None] * (1 - (grid * 2 - 1) ** 2)
    ).astype(int)
    samples = line[idx]
    cuts = (samples.min(axis=1) + samples.max(axis=1)) / 2
    contrast = np.abs(samples - cuts[:, None]).min(axis=1)
    best = contrast.argmax()
    return int(
        "".join("1" if v > cuts[best] else "0" for v in samples[best]), 2
    ), contrast[best]


def read_trial(name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
        raise ValueError("Invalid trial name")
    root = session()
    path = root / "metrics" / name
    log = (root / "net" / name / "avc").read_text()
    stamps = {int(v) for v in re.findall(r"BenchAvc: input (\d+) ", log)}
    meta = [s.split() for s in (path / "time").read_text().splitlines()]
    clock = [
        (float(b) - float(a), float(u) - (float(a) + float(b)) / 2)
        for t, a, b, u in (row for row in meta if row[0] == "clock")
    ]
    frames = [m for m in meta if m[0] == "frame"]
    if (
        len(clock) != 6
        or (path / "strip.rgb").stat().st_size != len(frames) * FRAME_BYTES
    ):
        raise ValueError("Incomplete recording")
    offset = min(clock)[1]
    strips = np.memmap(
        path / "strip.rgb",
        dtype=np.uint8,
        mode="r",
        shape=(len(frames), BOTTOM - TOP, WIDTH, 3),
    )
    rows = []
    for (_, n, a, b), strip in zip(frames, strips):
        value = decode(strip)
        if value is None:
            continue
        stamp, margin = value
        at = (float(a) + float(b)) / 2
        age = (at + offset - stamp + 2**31) % 2**32 - 2**31
        if margin >= 25 and age >= 0 and stamp in stamps:
            rows.append((int(n), stamp, age, margin, float(b) - float(a), at))
    if len(rows) < len(frames) * 0.5 or not rows:
        raise ValueError(f"{name}: only {len(rows)}/{len(frames)} samples matched")
    np.savetxt(
        path / "age.tmp",
        rows,
        delimiter=",",
        fmt="%.3f",
        header="sample,stripe_ms,age_ms,contrast_margin,capture_duration_ms,desktop_midpoint_ms",
    )
    (path / "age.tmp").replace(path / "age.csv")
    print(
        name,
        len(rows),
        "of",
        len(frames),
        len(set(r[1] for r in rows)),
        "distinct",
        np.round(np.percentile(np.array(rows)[:, 2], [50, 95, 99, 100]), 1),
    )


if __name__ == "__main__":
    read_trial(sys.argv[1])
