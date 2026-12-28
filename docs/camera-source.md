# Camera Pro · PC copy in build 34

[Setup and limits](camera-pro.md#save-a-second-video-from-the-pc) · [Live clips](camera-source-live.csv) · [Wi-Fi replay](camera-source-replay.csv)

This report covers build 34. [Build 35](camera-budget.md) changes what happens when the buffer fills and adds an optional 60-second window.

A PC copy takes its pictures from the same camera stream as the original phone recording. It can recover a picture the relay saw before Wi-Fi pacing or a blocked socket caused the viewer to miss it. It cannot repair a slow source, replace a picture the game never published or make the live viewfinder respond faster.

## How the second save works

The setting is off by default. The Android app never requests a buffer for a web pairing. With secure pairing, the app identifies each new viewing connection with a random ID. Pressing Record with the option enabled requests a temporary buffer for that stream and camera route. The native relay keeps references to the original timestamped JPEGs before making live delivery decisions. It does not start a second camera, write a video to the PC or add catch-up pictures to the live stream.

- The relay accepts at most two simultaneous recordings or transfers per Android listener. Each buffer is limited to 24 MiB, 910 pictures and 35 seconds. It samples at up to about 30 fps. Untimed frames, a change of route, a disconnect, a backwards timestamp, expiry or exceeding a limit clear the buffer.
- After a manual stop, Android saves and verifies the ordinary MP4 first. If that succeeds, it requests pictures between the first and last source timestamps received during the recording. The relay releases the buffer for a single download. Requests need the pinned listener's Android authentication and matching viewer and recording IDs.
- Android checks frame bounds, route, dimensions, increasing publication times and coverage. The second video must span at least 90% of the first-to-last received source interval and at least 250 ms. The extra file uses its own first picture as time zero. It can miss the beginning while the request reaches the relay. The phone's initial still and the final hold can also change the difference in duration.
- Android encodes the downloaded pictures using the existing video encoder and MP4 verification path. Cancellation or a short transfer leaves the original in Movies. Losing the camera before Stop ends the original and skips the second save. A process kill during encoding can still leave a recoverable private draft.

## Wi-Fi replay

We took the first 500 timed JPEGs from each of the [previously collected game streams](camera-jpeg.md), repeated the sequence and assigned a regular 40 ms publication interval. Both phones recorded simultaneously for about 15 seconds per window in the order PengVIn, Vodka, Vodka, PengVIn. This changes the speed of the scenes, particularly on Vodka. The replay isolates the path from a known 25 fps feed. It cannot measure in-game capture or desktop frame time.

All eight PC copies had 40 ms picture intervals. The eight originals contained 23 intervals over 250 ms, with a worst gap of 920 ms. The originals contained 2,469 frames over 124.46 seconds and the copies 3,053 over 122.12 seconds. Copies appeared about 2.5–7.6 seconds after Stop. The interval statistics describe timestamps, including pictures with little visible change.

## In-game checks

The desktop ran PengVIn on Linux and stock Vodka VISE under Proton Experimental, frame generation off, with separate game and save copies. We used the packaged PengVIn plugin, Vodka VISE plugin and Linux relay. Both phones used separate build 34 preview installs. The Fold7 used wireless debugging and the REDMAGIC 9 Pro used USB for instrumentation. Both streamed on router Wi-Fi with empty ADB forward and reverse lists. We checked the app's saved secure pairing, the device and host wireless routes and established relay peers. The desktop model service was stopped during gameplay.

Both phones recorded simultaneously at JPEG quality 62. Each complete sweep sent alternating horizontal look commands for about 16 seconds. The first PengVIn run sent 475 commands. The second run lost the camera route partway through and a look request returned HTTP 409. Both originals saved and decoded. Neither handset produced a PC copy. Their longest frame intervals were 659 and 612 ms. The reason for the route change is unresolved. The table excludes that interrupted attempt and includes the replacement sweep with 476 commands. The CSV retains the two interrupted clips with blank availability times. In Vodka the camera tile was unavailable in the truck. Both Vodka sweeps took place on foot.

The frame rate divides total frames by total video duration. The peak interval is the longest hold between two pictures in any clip in the row. A changed pair has a mean absolute difference above three levels on successive 32 × 32 grayscale thumbnails. The last column shows seconds until each file was observed after Stop. The test polled the handset file list roughly once per second and issued the two Stop taps concurrently. These estimates include measurement delays and do not time the final UI update.

| Game | Phone | Video | Clips | Saved fps | Gaps over 250 ms | Peak interval (ms) | Changed pairs | File seen after Stop (s) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | original | 2 | 18.5 | 0 | 229.5 | 576 | 1.15, 1.29 |
| PengVIn | REDMAGIC | original | 2 | 18.49 | 0 | 229.5 | 576 | 1.1, 1.09 |
| PengVIn | Fold7 | copy | 2 | 18.5 | 0 | 229.5 | 576 | 1.15, 1.29 |
| PengVIn | REDMAGIC | copy | 2 | 18.5 | 0 | 229.5 | 576 | 2.16, 4.28 |
| Vodka | Fold7 | original | 2 | 17.43 | 13 | 571.8 | 389 | 1.14, 1.08 |
| Vodka | REDMAGIC | original | 2 | 17.47 | 12 | 751.6 | 389 | 0.05, 0.05 |
| Vodka | Fold7 | copy | 2 | 25.54 | 0 | 76.2 | 547 | 3.96, 4.03 |
| Vodka | REDMAGIC | copy | 2 | 25.56 | 0 | 76.2 | 542 | 4.27, 4.31 |

**Vodka.** The four originals showed 25 intervals longer than 250 ms. All four copies stayed at or below 76.22 ms, with 1,089 changed pairs compared with 778 in the originals. The two Vodka sweeps sent 469 and 471 commands. The copies were 136–287 ms shorter. The large improvement is specific to these paired recordings. It does not establish a change in the live network or frame rate of the game.

**PengVIn.** Neither version had a gap above 250 ms during the two completed sweeps. Both versions yielded the same count of changed pairs. The copies were 26–81 ms shorter. Recording twice has a cost in storage and transfer time, even when the phone already receives the full sequence.

All 18 live movies passed transfer SHA-256, single-track, opening keyframe, increasing timestamp and complete FFmpeg decode checks. They contained 5,611 frames over 287 seconds. Each had at least 167 changed thumbnail pairs. Both phones shared the network and each game ran in a single session. We did not compare battery draw, CPU cost or live latency with the feature on versus off. We used isolated preview app IDs on both phones, with the same Java sources as the bundled app.

## Reproduction and coverage

- Follow [the setup guide](camera-pro.md#save-a-second-video-from-the-pc). Use a separate save and check the camera is available before starting. Keep both phones in the viewfinder until both transfers finish. Reopen the camera after a route change. To compare the saved videos, pull the files in creation order, check their hashes against the handset and run `python3 scripts/benchmark/clips.py --motion original.mp4 copy.mp4`.
- The CSV columns record the game or footage source, window, handset, video, decoded frame count, track duration, average fps, median, p95 and maximum frame intervals, count and excess duration of gaps over 250 ms, changed pairs and the approximate file availability delay. Excess sums only the portion of each interval beyond 250 ms.
- `bash scripts/check.sh` includes the relay tests for session isolation, explicit start, bounds, expiry, route change, trimming and cancellation. Android transport tests check truncated and malformed copies, wrong routes, timing and span limits.
- `IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py` uses a disposable Android emulator, the relay and a synthetic moving pattern. It checks default-off setup, secure pairing, manual stop, two decodable movies, the marker clock, the square crop and automatic camera exit with only one movie saved. Only the emulator uses a reverse tunnel.
- In a separate signed emulator upgrade from build 33 to 34, the original 23-frame clip kept its SHA-256 digest. Saved pairing, Last clip, recording details, playback pixels, volume-down start and stop, route changes and background saving passed. The emulator reported H.264 decoder warnings during playback. The player reached replay, and FFmpeg separately decoded each transferred file.
- With `--slow`, the test applies a temporary Go build overlay that delays every downloaded picture by 180 ms. The signed app completed a two-video save, then **Skip copy** left exactly one 38-frame movie with the original SHA-256 digest. A subsequent camera exit still saved only the original.

[Build 36](camera-transfers.md) includes cancellation on both physical phones. Native Windows, maximum-duration clips on congested networks and process death during the second save need separate qualification.
