"""Compare short Camera Pro tracks with an independent desktop publication log."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np


def timeline(values):
    # More than one picture inside the matching window would inflate the vote.
    if (not values or values[0] != 0
            or any(type(v) is not int or v < 0 or v > 3_600_000_000 for v in values)
            or any(b - a <= 16 for a, b in zip(values, values[1:]))):
        raise ValueError('Expected increasing relative integer microseconds')
    return np.asarray(values, dtype=np.int64)


def compare(published, movie):
    """Find a unique constant offset. Fail closed on ambiguous or drifting clocks."""
    src, pts = timeline(published), timeline(movie)
    if len(movie) < 21 or len(movie) * len(published) > 4_000_000:
        raise ValueError('Use short clips with at least 20 post-start samples')

    # Exclude the picture already on screen at Record. The remaining stamps
    # usually preserve source timing, rounded to the MP4 track time base.
    offsets = (src[:, None] - pts[None, 1:]).ravel()
    offsets.sort()
    # Score each possible 16 us window without bin-boundary artifacts.
    votes = np.searchsorted(offsets, offsets + 16, side='right') - np.arange(len(offsets))
    peak = votes.argmax()
    shift = offsets[peak] + 8
    alternative = int(votes[np.abs(offsets + 8 - shift) > 16].max(initial=0))
    if votes[peak] < .90 * (len(movie) - 1) or alternative >= .5 * votes[peak]:
        raise ValueError('Weak or ambiguous publication match')

    targets = pts + shift
    left = np.searchsorted(src, targets - 8)
    matched = left < np.searchsorted(src, targets + 8, side='right')
    matched[0] = False
    pauses = []
    for i in np.flatnonzero(np.diff(pts) > 250_000):
        if not (matched[i] and matched[i + 1]):
            raise ValueError('Missing publication at pause endpoint')
        a, b = left[i:i + 2]
        pauses.append(dict(start_us=movie[i], duration_us=movie[i + 1] - movie[i],
                           between=int(b - a - 1), max_source_us=int(np.diff(src[a:b + 1]).max())))
    return dict(samples=len(movie) - 1, matched=int(matched.sum()),
                alternative=alternative, pauses=pauses)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    runs = json.loads(gzip.decompress(args.evidence.read_bytes()))
    for runner, run in runs.items():
        for phone, track in run['tracks'].items():
            print(runner, phone, json.dumps(compare(run['published_us'], track)))
