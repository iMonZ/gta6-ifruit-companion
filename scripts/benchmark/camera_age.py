"""Estimate viewfinder freshness from an instrumented clip_source replay.

Frame rows contain desktop scheduled publication and handset decoder handoff
times. Clock rows contain host probe start, host probe end and handset uptime.
All times are monotonic microseconds. No raw video or synchronized clocks needed.
"""
from bisect import bisect_right
import math
import statistics


def timeline(frames, clocks, start, stop):
    """Return clock diagnostics and chronological picture ages every 10 ms."""
    if len(clocks) != 8 or any(b < a for a, b, _ in clocks):
        raise ValueError("Missing or invalid clock observations")
    if clocks[3][1] > start or clocks[4][0] < stop or stop <= start:
        raise ValueError("Clock probes must bracket the marked window")
    if any(b > c or d > e for (_, b, d), (c, _, e) in zip(clocks, clocks[1:])):
        raise ValueError("Unordered clock observations")
    # Android /proc/uptime reports hundredths. Use the center of that bin.
    estimates = [(b - a, u + 5000 - (a + b) / 2) for a, b, u in clocks]
    rtt, offset = min(estimates)
    drift = abs(min(estimates[:4])[1] - min(estimates[4:])[1])
    if not frames or any(x >= y or a >= b for (x, a), (y, b) in zip(frames, frames[1:])):
        raise ValueError("Missing or unordered handoffs")
    source = [stamp for stamp, _ in frames]
    arrival = [end - offset for _, end in frames]
    if arrival[0] > start or arrival[-1] < stop:
        raise ValueError("Handoffs do not cover recording")
    if any(stamp - end > (rtt / 2 + 5000 + drift) for stamp, end in zip(source, arrival)):
        raise ValueError("Scheduled source in the future")
    # A held picture keeps aging while a read is blocked. Sampling only
    # successful decodes would make a frozen screen disappear from the data.
    ages = [t - source[bisect_right(arrival, t) - 1] for t in range(start, stop, 10_000)]
    return dict(handoffs=bisect_right(arrival, stop) - bisect_right(arrival, start),
                min_rtt_ms=round(rtt / 1000, 2), offset_change_ms=round(drift / 1000, 2)), ages


def measure(frames, clocks, start, stop):
    stats, ages = timeline(frames, clocks, start, stop)
    ages.sort()
    return dict(stats, age_p50_ms=round(statistics.median(ages) / 1000, 2),
                age_p95_ms=round(ages[math.ceil(.95 * len(ages)) - 1] / 1000, 2),
                age_max_ms=round(ages[-1] / 1000, 2),
                age_over250_pct=round(100 * (len(ages) - bisect_right(ages, 250_000)) / len(ages), 2))
