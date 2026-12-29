"""Check one interrupted PC-copy transfer against both saved movie timelines."""
import argparse
import gzip
import json
import math
import subprocess
from pathlib import Path

from record_timeline import validate_samples
from recording_exit import long_gaps, verify_clip


def check_transfer(cut, source):
    completed, remaining, jpeg_bytes = cut
    if (completed < 1 or remaining < 1 or completed != (len(source) + 1) // 2
            or completed + remaining != len(source) or len(source) > 1810
            or not 46 <= jpeg_bytes <= 96 * 1024
            or any(b <= a for a, b in zip(source, source[1:]))):
        raise ValueError('Incomplete transfer or invalid cut point')


def read_copy(lines):
    """Parse numerical IFCopy events from one recording only."""
    cut = None
    resumed = False
    source = []
    for line in lines:
        fields = line.split()
        if not fields or fields[0] not in ('cut', 'resume', 'copy'):
            continue
        values = list(map(int, fields[1:]))
        if fields[0] == 'cut' and cut is None and len(values) == 3:
            cut = values
        elif fields[0] == 'resume' and cut and not resumed and values == cut[:2]:
            resumed = True
        elif fields[0] == 'copy' and resumed and len(values) >= 2 and values[0] == len(source):
            source.extend(values[1:])
        else:
            raise ValueError('Missing, repeated or reordered PC copy event')
    if not resumed:
        raise ValueError('No confirmed retry')
    check_transfer(cut, source)
    return cut, source


def predict(times, clock):
    """Predict integer FFprobe microseconds for a 90 kHz track, without fitting."""
    if (clock not in ('direct', 'uniform') or not times or times[0] != 0
            or any(a >= b for a, b in zip(times, times[1:]))):
        raise ValueError('Unknown clock or invalid input timeline')
    # Android MPEG4Writer STTS timing, including signed division toward zero.
    # https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libstagefright/MPEG4Writer.cpp#4154
    previous = duration = ticks = 0
    track = []
    for stamp in times:
        interval = (stamp * 9 + 50) // 100 - (previous * 9 + 50) // 100
        if clock == 'uniform' and duration and duration != interval:
            numerator = (duration - interval) * 1_000_000 + 45_000
            adjustment = (1 if numerator >= 0 else -1) * (abs(numerator) // 90_000)
            if abs(adjustment) < 100:
                stamp += adjustment
                interval = duration
        previous, duration = stamp, interval
        ticks += interval
        track.append((ticks * 100 + 4) // 9)
    return track


def check_track(pts, expected, clock):
    if (len(pts) < 2 or len(pts) != len(expected) or pts[0] != 0
            or any(b <= a for a, b in zip(pts, pts[1:]))):
        raise ValueError('Missing or reordered movie samples')
    error = max(abs(a - b) for a, b in zip(pts, expected))
    if pts != predict(expected, clock):
        raise ValueError('Movie differs from predicted MP4 timestamps')
    return error


def compare(phone, selected, pc, source, clock='direct'):
    """The phone submits its initial still separately. Align later samples by publication."""
    phone_error = check_track(phone, [0] + [pts for stamp, pts in selected], clock)
    pc_error = check_track(pc, [stamp - source[0] for stamp in source], clock)
    gaps = []
    for i, (a, b) in enumerate(zip(phone, phone[1:])):
        if b - a <= 250000:
            continue
        interior = None
        if i:
            start, end = selected[i - 1][0], selected[i][0]
            interior = sum(start < t < end for t in source)
        gaps.append(dict(start_us=a, gap_us=b - a, interior=interior))
    return dict(phone_error_us=phone_error, pc_error_us=pc_error, gaps=gaps)


def cross_check(desktop, source, cut):
    """A second viewer can miss publications. Keep those counts separate."""
    if not desktop or any(size <= 0 or not source[0] <= stamp <= source[-1]
                          for stamp, size in desktop):
        raise ValueError('Invalid desktop observation window')
    sizes = {}
    for stamp, size in desktop:
        if sizes.setdefault(stamp, size) != size:
            raise ValueError('Conflicting JPEG lengths')
    # The interrupted JPEG must be read again, starting with its length.
    if sizes.get(source[cut[0]]) != cut[2]:
        raise ValueError('Interrupted picture differs from desktop observation')
    return dict(matched=len(sizes.keys() & set(source)), extra=len(sizes.keys() - set(source)))


def verify(trial, clips=None):
    if (len(trial['indicators']) != 2 or not all(.33 < x <= 1 for x in trial['indicators'])
            or trial['commands'] <= 0 or not 0 <= trial['late_ms'] < math.inf
            or not 0 < trial['afterStop'] < math.inf or trial['resume'] != trial['cut'][:2]):
        raise ValueError('Incomplete pan, missing indicator or retry mismatch')
    for role in ('phone', 'pc'):
        data, track = trial[role + '_file'], trial[role]
        metrics = data['media']
        if (data['time_base'] != '1/90000' or len(track) < 2 or metrics['frames'] != len(track)
                or not 0 < metrics['changes'] < len(track) or not 30 < metrics['seconds'] <= 61
                or metrics['over250'] != len(data['gaps'])
                or data['gaps'] != long_gaps([(t, None) for t in track])
                or metrics['max_ms'] != round(max(b - a for a, b in zip(track, track[1:])) / 1000, 2)):
            raise ValueError('Media or gap count mismatch')
        if clips:
            name = f"{trial['runner']}-{trial['phone_model']}-{role}.mp4"
            if Path(name).name != name or [t for t, _ in verify_clip(data, clips / name)] != track:
                raise ValueError('Movie differs from archived timestamps')
            base = subprocess.check_output([
                'ffprobe', '-v', 'error', '-show_entries', 'stream=time_base',
                '-of', 'csv=p=0', clips / name], text=True).strip()
            if base != data['time_base']:
                raise ValueError('Unexpected track time base')
    if trial['counts']['encoded'] != len(trial['phone']):
        raise ValueError('Wrong encoded frame count')
    check_transfer(trial['cut'], trial['source'])
    validate_samples(trial['rows'], trial['counts'], allow_heartbeat=True)
    selected = [(s, t) for s, _, t in trial['rows'] if t >= 0]
    clock = {'Fold7': 'direct', 'REDMAGIC': 'uniform'}[trial['phone_model']]
    result = compare(trial['phone'], selected, trial['pc'], trial['source'], clock)
    received = trial['rows']
    # Arrival and saved time have different clocks. Match by publication.
    admitted = [row for row in received if row[2] >= 0]
    arrivals = {s for s, _, _ in received}
    by_time = {t: row for t, row in zip(trial['phone'][1:], admitted)}
    for gap in result['gaps']:
        if gap['interior'] is None:
            continue
        t = gap['start_us']
        first, a, _ = by_time[t]
        last, b, _ = by_time[t + gap['gap_us']]
        gap['arrival_span_us'] = b - a
        gap['also_received'] = sum(first < s < last and s in arrivals for s in trial['source'])
    result['arrival_gaps'] = sum(b[1] - a[1] > 250_000 for a, b in zip(received, received[1:]))
    # Preserve the initial exploratory 15 us check on both sides of the retry.
    cut = trial['cut'][0]
    actual = trial['pc']
    shifted = [abs(t - (s - trial['source'][0])) > 15 for t, s in zip(actual, trial['source'])]
    result['pc_over15'] = [sum(shifted[:cut]), sum(shifted[cut:])]
    result.update(cross_check(trial['desktop'], trial['source'], trial['cut']))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--clips', type=Path, help='Recheck private Runner-Handset-phone.mp4 and -pc.mp4 files')
    args = parser.parse_args()
    for trial in json.loads(gzip.decompress(args.file.read_bytes())):
        print(trial['runner'], trial['phone_model'], json.dumps(verify(trial, args.clips)))
