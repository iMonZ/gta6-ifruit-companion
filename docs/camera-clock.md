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

We also installed the signed build 28 APK over build 27 in a disposable emulator. The existing pairing, Last clip shortcut, recording details and original 23-frame MP4 digest survived the upgrade. The physical phones retained their original installs. The handset replay used recorded footage. The next experiment used live game cameras.

## Live game recordings

**December 28, 2026.** All [24 movies](camera-live-28.csv) decoded successfully. Each contained at least one interval over 250 ms. The two games averaged close to 16.6 saved frames per second, yet Vodka recordings spent over three times as much time held beyond the 250 ms threshold.

| Game | Phone | Saved fps | Gaps over 250 ms | Longest gap | Clip time beyond 250 ms | Mean p95 viewfinder age | Viewfinder time over 250 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 16.69 | 13 | 682 ms | 2.22% | 464 ms | 12.9% |
| PengVIn | REDMAGIC | 16.45 | 15 | 995 ms | 2.98% | 502 ms | 14.4% |
| Stock Vodka | Fold7 | 16.39 | 56 | 1,647 ms | 11.84% | 950 ms | 36.8% |
| Stock Vodka | REDMAGIC | 16.91 | 61 | 869 ms | 6.58% | 668 ms | 37.5% |

Each row covers six recordings. Saved fps divides total frames by total clip duration. Clip time beyond 250 ms sums only the part of each interval exceeding that threshold, divided by total duration. Viewfinder columns average six clip measurements and include time spent holding a picture. The live decoder and movie recorder sample pictures separately.

### Where the pictures went

We matched every one of the 10,281 timed JPEGs read by the phones to its publication timestamp in an independent desktop stream. We then matched each saved movie packet to the recording queue. No queue overflowed. The largest difference between replay and saved timestamps was 104 microseconds.

- In **143 of 145 [long intervals](camera-live-28-intervals.csv)** the desktop saw intermediate pictures missing from the phone's reads. This occurred in 26 of 28 on PengVIn and all 117 on Vodka. In 117 of these 143 intervals the phone finished reading the two endpoint pictures less than 50 ms apart. This is consistent with catching up after a backlog. The relay selects frames separately for each viewer, so these data cannot distinguish server pacing, socket delays and radio conditions.
- In Vodka trial 5 the Fold7 saved a **1,647 ms** interval. The reader finished the two JPEGs just **7.6 ms** apart. The desktop saw 69 pictures in between. The phone read none of them. Changing the movie clock alone cannot restore those pictures.
- The other two intervals were the same **468 ms** pause on both phones in PengVIn trial 1. The desktop stream also had a gap. These observations cannot locate the stall inside the game, the plugin or the relay.

### What changed on the same inputs

Replaying the phones' read timestamps through the build 27 and 28 queues increased admitted frames from 8,838 to 8,925 and reduced total time beyond 250 ms from **38.644 to 31.765 seconds** (17.8%). Eight recordings had less excess time and 16 were unchanged. The longest individual interval grew from 1,395 to 1,647 ms. The new clock preserved that real publication gap. Build 27 is an offline comparison on the same reads. Only build 28 recorded these live sessions.

| Game | JPEG quality | Mean bytes per observed picture | Saved fps | Clip time beyond 250 ms | Mean p95 viewfinder age |
| --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | 45 | 23,751 | 17.09 | 1.88% | 485 ms |
| PengVIn | 62 | 28,721 | 16.05 | 3.31% | 481 ms |
| Stock Vodka | 45 | 16,532 | 16.75 | 9.77% | 868 ms |
| Stock Vodka | 62 | 19,645 | 16.54 | 8.70% | 750 ms |

Smaller JPEGs did not consistently reduce pauses. Keep the current quality setting. Each setting had three paired windows per game. Picture size averages three desktop window means. The phones shared a link and scene in each pair, and the sessions ran at different times. The comparison cannot isolate the runner, scene or wireless load.

### Collection and checks

We used the packaged Linux relay and game plugins from `cbdf97b`, isolated game profiles and a separate build 28 handset preview logging read and decoder times. Vodka used the stock runner with frame generation off and `VKD3D_CONFIG=single_queue`. Both phones received the live viewfinder through HTTPS over the normal Wi-Fi router. We checked WLAN routes, established relay connections and empty ADB forward and reverse lists. REDMAGIC used USB for instrumentation and Fold7 used wireless ADB. The local model was paused during gameplay. The desktop observer logged timestamps and sizes in RAM.

Each recording used about 22 seconds of alternating horizontal pans. PengVIn used quality 62, 45, 45, 62, 62, 45. Vodka reversed those settings. Both phones recorded simultaneously. We checked transfer hashes, a single silent 512 × 512 AVC track, keyframe and increasing timestamps, full FFmpeg decode and motion. The movies contained 8,925 frames over 537.39 seconds with at least 155 changing thumbnail pairs per clip. We removed verified preview-owned handset copies and the two temporary apps, checked original companion package lists, restored lab binaries and restarted the model.

The desktop observer saw 2,607 pictures during the PengVIn windows and 5,973 during Vodka. We estimated publication time using the shortest desktop delivery delay on each route as zero. We probed handset uptime four times before and after each window. Minimum round trips ranged from 21.60 to 46.66 ms and the largest offset change was 15.63 ms. We sampled the latest decoder handoff every 10 ms between desktop tap completion marks. Tap completion can lag handset input. Clock asymmetry, the shortest desktop delivery delay, final UI draw and physical scanout remain unmeasured. These results cover game-to-phone Camera Pro. See the [separate Android tile study](flight-video.md) for phone-to-game H.264.

The [relative timestamps](camera-live-28.json.gz) contain no footage. Follow the [replay steps](../scripts/benchmark/README.md#matching-saved-pauses-to-live-pictures) to regenerate the event and age tables or run either recording queue.
