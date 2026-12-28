# Camera Pro recording timestamps · build 28

**Keep the original publication time through late delivery.** A frame that arrives late can still fill a gap in the recording. Build 28 preserves its place in the movie for relative delays of up to 3.5 seconds. The live decoder still takes the newest available picture. This change does not wait for missing pictures, change the network timeout or duplicate frames.

## What changed in the recorder

The [Android queue](../android/src/com/gta6/ifruit/ClipQueue.java) anchors the publication time of the first timed JPEG to elapsed recording time. Previously it reset that mapping when publication and receipt drifted apart by more than one second in either direction. During a slow read this could timestamp a delayed picture at its arrival time. Pictures that followed it in a burst could then appear too late in the movie or fall outside the sampling window.

Build 28 allows delayed pictures up to the duration of the socket read timeout. The one-second tolerance for a timestamp running ahead is unchanged. Larger discontinuities reset the mapping. Old hosts without timing markers still use arrival time. The queue retains its route check, memory limits, duplicate suppression and maximum sampling rate.

## Same arrivals, two implementations

We logged 2,858 [publication and arrival pairs](camera-clock-input.csv.gz) across eight recordings in separate build 28 preview installations. We passed each trace through the build 27 and build 28 Java queues with immediate draining. The replay includes an opening still at zero. No recording queue overflowed on either physical phone. The build 28 replay produced all 2,625 timestamps found in the corresponding MP4s. The largest absolute timestamp difference was 142 microseconds.

| Fold7 trace | Largest relative delay | Build 27 longest interval | Build 28 longest interval | Change in admitted frames |
| --- | ---: | ---: | ---: | ---: |
| Experimental relay, history3 | 1,118 ms | 1,186 ms | 1,114 ms | +1 |
| Packaged relay, base3 | 1,103 ms | 1,194 ms | 682 ms | 0 |
| Packaged relay, base4 | 1,218 ms | 1,309 ms | 705 ms | +5 |
| Experimental relay, history4 | 920 ms | 705 ms | 705 ms | 0 |

All four REDMAGIC traces stayed below the original threshold. Frame counts and gap statistics were identical there. Across all eight traces, the [queue comparison](camera-clock.csv) retained 44 intervals longer than 250 ms in both versions. Total time beyond 250 ms fell from **12.163 to 10.353 seconds** (14.9%). These are results for the same received pictures. They cannot establish a network improvement, predict a future session or recover a picture that never reached the phone.

## Why the packaged relay still prioritizes fresh pictures

We compared the existing relay with a [test-only Go overlay](../scripts/benchmark/build_camera_history.py). The experiment retained up to 16 timed camera JPEGs per viewer, at least 36 ms apart. For a 200–650 ms send gap it could send one intermediate picture, or two above 370 ms, before the latest one. It capped additional bytes per recovery at 80 KiB. Untimed frames and changes of route cleared the history.

The fixture looped the same 300 moving game pictures from a PengVIn recording at 44 frames/s, JPEG quality 78. Both physical phones recorded simultaneously over HTTPS on the normal Wi-Fi router. We checked the active relay peers, desktop Wi-Fi route, handset wireless interfaces and empty ADB forward and reverse lists. ADB used USB for REDMAGIC and Wi-Fi for Fold7. The fixture used a private config and a loopback game endpoint. This was a controlled replay, not another live game run.

Each window used fresh connections and about 22 seconds of recording. The first four windows used the build 27 preview in the order packaged, history, history, packaged. The next four used the build 28 preview in reverse policy order. Each block used the same control relay binary. The phones in a pair shared network conditions. The blocks ran at different times and the second preview logged additional recording timestamps. Compare relay choices **within** each block. Use the matched replay above for the recorder change.

| Preview | Relay | Saved fps | Gaps over 250 ms | Worst gap | Clip time beyond 250 ms | Mean p95 viewfinder age | Viewfinder time over 250 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 27 | Packaged | 15.08 | 28 | 591 ms | 3.83% | 557 ms | 31.1% |
| 27 | History | 14.13 | 8 | 1,331 ms | 5.88% | 795 ms | 39.3% |
| 28 | Packaged | 14.77 | 34 | 705 ms | 6.55% | 693 ms | 31.4% |
| 28 | History | 14.43 | 10 | 1,114 ms | 4.97% | 813 ms | 40.8% |

The extra pictures reduced the number of long intervals in both blocks. The longest pause increased and the live viewfinder spent more time showing older pictures in both. The experiment stays out of the packaged relay.

Each row combines four clips. Saved fps uses total frames divided by total duration. Excess clip time sums the portion of each gap beyond 250 ms, divided by total duration. Viewfinder metrics average four per-clip measures. We sampled the latest picture handed from the decoder to the app every 10 ms, relative to scheduled replay time. This counts time while an old picture is held. It excludes the final UI draw and physical scanout. The shortest clock-probe round trips ranged from 24.6 to 39.4 ms. Offset estimates before and after a window differed by up to 15 ms. Directional asymmetry is unknown.

All [16 clips](camera-history.csv) passed transfer hash, timestamp and full FFmpeg decode checks. They contained 5,241 frames in 359 seconds, with at least 268 changing thumbnail pairs per file. See [reproduction steps](../scripts/benchmark/README.md#camera-pro-recording-clock-and-viewfinder-freshness).

## Signed Android packages

A disposable Android 16 emulator replayed a different fixture. It repeated a JPEG for 1.28 seconds, then sent eight real updates covering 240 ms of source time each at 80 ms delivery intervals. Later it withheld four ordinary updates to produce a genuine 400 ms source gap.

| Signed build | Frames | Longest saved interval | Time beyond 250 ms |
| --- | ---: | ---: | ---: |
| 27 | 35 | 1,044.48 ms | 794.48 ms |
| 28 | 41 | 400.00 ms | 150.00 ms |

Build 27 failed the source-interval assertion. Build 28 retained the intended 400 ms pause and passed the 80 ms timestamp grid check. Both movies decoded independently. The [camera suite](../android/tests/camera_emulator.py) uses local emulator networking. The physical Wi-Fi trials used separately signed previews with timing logs.

We also installed the signed build 28 APK over build 27 in a disposable emulator. The existing pairing, Last clip shortcut, recording details and original 23-frame MP4 digest survived the upgrade. The physical phones retained their original installs. The recorded source was replayed footage, so live game verification of build 28 is still needed.
