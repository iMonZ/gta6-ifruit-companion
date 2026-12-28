"""Join one continuous Android UDP burst to relay assembly and feedback by picture number."""
import csv
import gzip
import json
import sys


def events(rows, kinds):
    by_kind = {k: {} for k in kinds}
    for t, k, n, value in rows:
        if k not in kinds or n in by_kind[k] or n <= 0:
            raise ValueError("Unexpected event or repeated sequence. Split separate UDP bursts.")
        by_kind[k][n] = (t, value)
    return (by_kind[k] for k in kinds)


def summarize(phone, host, receiver):
    sent, finished, read = events((row for row in phone if row[1] not in (0, 4)), (1, 2, 3))
    complete, reply = events(host, (5, 6))
    if not (list(sent) == list(range(1, len(sent) + 1)) and sent.keys() == finished.keys()
            and read.keys() <= reply.keys() <= complete.keys() <= sent.keys()):
        raise ValueError("Missing send, assembly or reply")
    for n, (t, size) in sent.items():
        if size <= 0 or finished[n][0] < t or (n in complete and complete[n][1] != size):
            raise ValueError("Picture size or timing mismatch")
    for n, (t, code) in reply.items():
        if code not in (204, 205) or t < complete[n][0]:
            raise ValueError("Unexpected response")
        if n in read and (read[n][1] != code or read[n][0] < finished[n][0]):
            raise ValueError("Invalid feedback match")

    # Use only differences of offsets. Phone, capture and relay clocks
    # have unrelated origins. Do not infer absolute one-way latency.
    startup = {n: sent[n][0] - stamp * 1000 for n, (_, stamp) in finished.items()}
    forward = [t - sent[n][0] for n, (t, _) in complete.items()]
    service = [t - complete[n][0] for n, (t, _) in reply.items()]
    back = [t - reply[n][0] for n, (t, _) in read.items()]
    accepted = [n for n in sent if n in reply and reply[n][1] == 204]
    delays = [t - sent[n][0] for n, (t, code) in read.items() if code == 204]
    if not delays:
        raise ValueError("No matched acceptances")
    avc = [(t, size) for t, kind, size in receiver if kind == "avc"]
    if [size for _, size in avc] != [sent[n][1] for n in accepted]:
        raise ValueError("Receiver and relay accepted different pictures")
    stills = [t for t, kind, size in receiver if kind == "frame" and size and t <= avc[0][0]]
    gaps = [b - a for (a, _), (b, _) in zip(avc, avc[1:])]
    if not stills or not gaps or min(gaps) < 0:
        raise ValueError("Missing still or invalid receiver timestamps")
    tail = sorted(delays[-256:])
    return dict(
        sent=len(sent), assembled=len(complete), accepted=len(accepted), accepted_reads=len(delays),
        first_extra_ms=(startup[1] - min(startup.values())) / 1000, first_accepted=accepted[0],
        transition_ms=avc[0][0] - max(stills), receiver_max_ms=max(gaps),
        refreshes=sum(code == 205 for _, code in read.values()),
        feedback_p95_ms=tail[(95 * len(tail) + 99) // 100 - 1] / 1000,
        feedback_max_ms=max(delays) / 1000, over250=sum(t > 250_000 for t in delays),
        forward_extra_ms=(max(forward) - min(forward)) / 1000,
        relay_max_ms=max(service) / 1000, return_extra_ms=(max(back) - min(back)) / 1000,
    )


if __name__ == "__main__":
    with gzip.open(sys.argv[1], "rt") as fp:
        trials = json.load(fp)
    for index, (trial, rows) in enumerate(trials.items()):
        result = dict(trial=trial, **summarize(**rows))
        if not index:
            writer = csv.DictWriter(sys.stdout, result, lineterminator="\n")
            writer.writeheader()
        writer.writerow(result)
