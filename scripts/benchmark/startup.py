"""Match Android JPEG-to-AVC transitions to accepted pictures and desktop samples."""

from collections import Counter
import csv
import gzip
import json
import statistics
import sys

from feedback import events


def p95(values):
    return sorted(values)[(len(values) * 95 + 99) // 100 - 1]


def summarize(control, setup, deferred, clocks, epoch_change_ns, jpeg, avc, relay, observations):
    if control not in (0, 1) or setup < 0 or deferred != (not control and setup >= 66):
        raise ValueError("Inconsistent startup policy")
    if (len(clocks) != 6 or any(a > b for a, b, _ in clocks)
            or abs(epoch_change_ns) >= 1_000_000):
        raise ValueError("Insufficient clock measurements or wall clock discontinuity")
    if not jpeg or not avc or avc[0][1] != 0:
        raise ValueError("Missing still or first video input")
    complete, replies = events(relay, (5, 6))
    if ([n for n, _, _ in avc] != list(range(1, len(avc) + 1))
            or not replies.keys() <= complete.keys() <= set(range(1, len(avc) + 1))):
        raise ValueError("Repeated burst or missing input")
    for n, (t, size) in complete.items():
        if size <= 0 or size != avc[n - 1][2]:
            raise ValueError("Encoded picture length mismatch")
    accepted = {}
    for n, (t, code) in replies.items():
        if code not in (204, 205) or t < complete[n][0]:
            raise ValueError("Invalid reply")
        if code == 204:
            accepted[n] = t
    if not accepted or max(t for _, t in jpeg) >= min(accepted.values()):
        raise ValueError("Expected one transition into accepted video")
    first = min(accepted, key=accepted.get)
    last_stamp, last_reply = max(jpeg, key=lambda row: row[1])
    counts = Counter(x for x, _ in jpeg)
    counts.update(x for _, x, _ in avc)
    lookup = {x: n for n, x, _ in avc if n in accepted and counts[x] == 1}
    rtt, offset = min((b - a, u * 1000 - (a + b) / 2) for a, b, u in clocks)
    still = video = number = None
    ages = []
    unique = set()
    seen = set()
    presentation = []
    total = 0
    previous = None
    for a, b, stamp, contrast in observations:
        if b < a or (previous is not None and a < previous):
            raise ValueError("Out-of-order desktop observations")
        previous = b
        mid = (a + b) / 2
        steady = 1_000_000 <= mid < 17_000_000
        total += steady
        if contrast < 25:
            continue
        if (stamp == last_stamp and counts[stamp] == 1 and still is None
                and video is None and mid >= last_reply):
            still = mid
        n = lookup.get(stamp)
        if n is None or mid < complete[n][0]:
            continue
        if video is None:
            video, number = mid, n
        if steady:
            ages.append((mid + offset) / 1000 - stamp)
            unique.add(n)
            if n not in seen:
                presentation.append((mid - complete[n][0]) / 1000)
        seen.add(n)
    if video is None or not ages or min(ages) < 0:
        raise ValueError("No reliable desktop matches or invalid age")
    coverage = 100 * len(ages) / total
    # Keep transport evidence even when the timestamp stripe moves out of view.
    reliable = coverage >= 90
    return dict(
        setup_ms=setup, deferred=deferred, sent=len(avc), accepted=len(accepted),
        refreshes=len(replies) - len(accepted), unanswered=len(avc) - len(replies),
        accepted_first=first, observed_first=number,
        reply_gap_ms=(accepted[first] - last_reply) / 1000,
        to_observation_ms=(video - last_reply) / 1000,
        visible_gap_ms=(video - still) / 1000 if still is not None else None,
        samples=total, matched=len(ages), coverage_pct=coverage,
        distinct=len(unique), min_rtt_ms=rtt / 1000,
        age_median_ms=statistics.median(ages) if reliable else None,
        age_p95_ms=p95(ages) if reliable else None,
        over_250=sum(age > 250 for age in ages) if reliable else None,
        first_observations=len(presentation),
        assembly_to_observation_median_ms=(
            statistics.median(presentation) if reliable and presentation else None
        ),
        assembly_to_observation_p95_ms=p95(presentation) if reliable and presentation else None,
    )


if __name__ == "__main__":
    with gzip.open(sys.argv[1], "rt") as fp:
        trials = json.load(fp)
    for index, (name, trial) in enumerate(trials.items()):
        result = dict(trial=name, **summarize(**trial))
        if not index:
            writer = csv.DictWriter(sys.stdout, result, lineterminator="\n")
            writer.writeheader()
        writer.writerow({k: round(v, 3) if isinstance(v, float) else v for k, v in result.items()})
