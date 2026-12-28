# Camera Pro preview

Use the in-game phone camera on your Android handset. The app records the moving game picture. It never opens the handset camera or microphone. The preview saves silent H.264 video at 512 × 512. The available detail and motion depend on the game's viewfinder and stream.

## Make your first clip

1. Install the matching preview plugin, relay and Android app. In **Setup**, pair with your game, keep **Stabilize gyro camera** enabled and tap **Save and connect**.
2. Open the camera inside iFruit. Hold the handset still to establish the starting angle. Turn the handset to pan or drag across the viewfinder. Tap the gear to adjust sensitivity. Use **Gyro** to pause or resume motion input. Pinch or use **−** and **+** for zoom.
3. Tap **Record**. The button turns red and shows **Stop** with elapsed time. Record at least a second. Tap **Stop**, wait for **Saving…** to finish and tap **Last clip**. The built-in player offers pause, play and replay.
4. Find earlier videos in **Movies/iFruit** with your Android files or gallery app. Clips are ordinary shared media on the device and may be included in the device's photo backup settings. The game's photo gallery remains separate. Delete unwanted clips with the files or gallery app.

Gyro smoothing affects how the game responds to hand movement. It cannot remove shake that comes from the game itself or restore missing frames.

## Physical keys

Both settings start off. Open **Setup**, choose the combination you want and tap **Save and connect**.

| Photos | Video | Volume up | Volume down |
| --- | --- | --- | --- |
| Off | Off | System volume | System volume |
| On | Off | Take photo | Take photo |
| Off | On | System volume | Start or stop video |
| On | On | Take photo | Start or stop video |

Hold a button for a single action. The shortcuts require a live, focused camera with no covering prompt. The camera buttons on screen remain available without hardware shortcuts.

## Recovery and privacy

- **Waiting for a verified camera frame** means the plugin has not supplied a fresh camera picture matching the active screen. Check that the game has focus. Reopen the camera. The recording path needs PengVIn with frame routes or the updated Vodka VISE plugin. Untagged streams, including the legacy standalone source kit, can still use photos and zoom.
- Switching away from the camera, backgrounding the app, opening a dialog or losing a fresh stream ends recording. Check **Movies/iFruit** for the completed portion. Recording never resumes automatically. An OS process kill before finalization can lose the open clip.
- If saving fails, check free space and Android media settings. The app leaves 64 MiB of headroom, checks free space every second of incoming video and tries to finalize the clip when space runs low. A hard write failure can lose that clip. The app only clears its own unfinished media entry. Clips under a quarter second or missing a first keyframe are discarded.
- The player opens the last clip made by this installation. After a move or deletion, use your gallery app to locate other files. A new successful recording updates the shortcut.

## Reproduction

Run `bash scripts/check.sh` for the JVM and host regression suites. With a signed, synced APK, an Android 36 emulator image, Pillow, FFmpeg and the project test tools available, run the following in the project root.

```sh
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/camera_emulator.py
```

The test uses the APK served by a private relay and a disposable emulator. It feeds a moving marker in the top square and a magenta control panel below it. It inspects the track, timestamps and decoded pixels and checks that an unrelated next screen stays out of the recording. Its loopback connection and generated frames are for functional testing. They cannot measure physical Wi-Fi performance.

To check your own files with FFmpeg installed, run `python3 scripts/benchmark/clips.py path/to/clip.mp4`. The script reads local files, verifies the video format, presentation timestamps and first keyframe, then decodes the entire clip and compares the decoded count with the packet count. Its CSV reports frames per second over the full duration and gaps between consecutive presentation times. The 95th percentile uses nearest rank.

## Preview qualification · December 28, 2026

### Physical handsets, in game

Both phones recorded the same session simultaneously on each runner. The Fold7 used the cover screen, wireless ADB and an injected Volume Down key event. REDMAGIC 9 Pro used USB ADB and a tap on the recording control. The stream went over the normal router WLAN with Android HTTPS and no ADB forwarding or reverse mappings. The desktop model service was paused for gameplay and restored afterward. The phones used temporary, separately named debug packages with the same Java sources and resources as build 19. Their original apps remained installed.

The host used packaged Linux PengVIn and Vodka VISE plugins with separate game profiles, copied saves, a private display and frame generation off. Vodka ran under Proton Experimental with a single graphics queue. In each session the driver got out of the parked truck and opened Camera on foot. Manual recordings included changing the view with camera input and swipes. We stopped both phones, replayed their clips in **Last clip**, then made a second recording and exited Camera on REDMAGIC. Both phones saved that second recording automatically.

| Runner | Handset | Stop | Seconds | Frames | FPS | Median / p95 gap (ms) | Max gap (ms) | Gaps over 250 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | Manual | 24.38 | 218 | 8.94 | 91 / 240 | 823 | 10 |
| PengVIn | REDMAGIC | Manual | 24.32 | 210 | 8.64 | 93 / 228 | 836 | 8 |
| PengVIn | Fold7 | Camera exit | 8.80 | 75 | 8.52 | 99 / 337 | 460 | 5 |
| PengVIn | REDMAGIC | Camera exit | 8.91 | 79 | 8.87 | 92 / 332 | 445 | 6 |
| Vodka | Fold7 | Manual | 22.29 | 374 | 16.78 | 50 / 117 | 276 | 1 |
| Vodka | REDMAGIC | Manual | 22.34 | 356 | 15.93 | 52 / 122 | 255 | 1 |
| Vodka | Fold7 | Camera exit | 9.97 | 101 | 10.13 | 54 / 242 | 565 | 5 |
| Vodka | REDMAGIC | Camera exit | 9.91 | 101 | 10.19 | 60 / 310 | 406 | 10 |

All eight files had one H.264 video track, 512 × 512 pixels, a first keyframe and increasing presentation times. FFmpeg decoded all 1,514 frames. We verified each transferred file against its SHA-256 on the phone before removing the test copies from the handset. In-game graphics drawn inside the square, such as focus marks, can appear in the file. The Android control panel is outside the recording.

**Cadence remains uneven.** During the second PengVIn test the host frame counter advanced by 100 over 9.30 seconds. During the second Vodka test it advanced by 203 over 10.17 seconds. These polling intervals start before the recording control is pressed. Counts cover different windows and cannot establish a precise drop percentage. The host captures PengVIn's viewfinder with one outstanding GPU request. Android can coalesce received pictures, caps recording submissions at roughly 30 per second and replaces queued frames if the encoder lags. We have not isolated the contribution of these stages, network delivery or host load. Scene lighting, motion, test duration and game state differed. These runs do not rank the two runners.

**Screen identity.** On Vodka the home screen emitted four sampled frames with no marker. All four sampled camera frames carried generation 2. After exit, the phone was stowed and the observer had no active stream. We reopened iFruit and sampled four unmarked home frames followed by four camera frames marked 4. The app did not restart recording. The VISE plugin stores this generation when scheduling the GPU copy and checks it again after JPEG encoding.

### Signed Android package

A disposable Android 16 emulator installed the signed 0.11.0 APK, version code 19, served from the relay. The test recorded synthetic motion with a contrasting lower panel. Manual stop yielded 32 frames, a switch to another screen yielded 26 and Android Home yielded 28. The three clips decoded upright with the marker in motion and no panel in the sampled pixels. The test also checked replay, a held key, a missing frame marker and an empty pending-file list. Early runs exposed timing problems in the test harness while reading the live timer and opening the player. The passing test checked the button color, retried the player query and checked decoded colors after playback.

The signed [handset test](../android/tests/handset_emulator.py) drove the emulator gyroscope in opposite directions. At 8 Hz the total absolute camera command movement measured 190.5 counts with stabilization enabled and 572.4 disabled, a 66.7% reduction. Sustained pans measured −389.4 and +389.9 counts with smoothing, against an expected magnitude of 388.8. This measures filter response on virtual input. Physical hand tremor, shutter latency and a frame-by-frame comparison of stabilized footage still need measurement.

The JVM tests cover the reserve threshold, too-short and invalid output, stale screens and untagged frames. Real low-storage conditions, denied media writes, forced process death, long recordings, thermal impact and physical folding during capture remain unverified. No release was published.

## Recording cadence in the 1.0.0 preview

The live picture and recorder now have separate queues. The preview can still replace frames while Android is busy drawing. Once **Record** starts on a verified picture, the recorder copies incoming compressed JPEGs before preview coalescing. Its worker decodes and crops them off the UI thread. The queue holds up to 12 pictures plus the one being processed. It drops the oldest waiting picture if full. The camera session ends on a missing or different screen ID, an unexpected image size, a compressed picture over 384 KiB, or loss of the stream. An interruption does not start a new recording.

Both desktop plugins can include a second JPEG APP15 segment after the screen identifier. `IFTS1:` and twelve uppercase hexadecimal digits encode monotonic publication time in microseconds. This measures pacing at the desktop plugin. It cannot measure GPU capture time, the age of a displayed frame or touch latency. The recorder maps the intervals onto its own timeline, rate limits near 30 Hz and falls back to arrival time for older tagged hosts. It does not generate replacement frames. A capture stall can still appear as a pause in the movie.

The native relay normally keeps just the newest waiting picture. With an Android client requesting camera timing, it can retain a burst of up to eight small timed parts from the same screen (96 KiB per part). There is no wait to form a group. A change of screen, an untimed part or a break of at least 32 ms returns it to the latest picture. A stalled consumer skips queued pictures older than 32 ms when a newer one is available. This limit covers the relay queue only. Socket, Wi-Fi and encoder delays can be longer.

### Physical Wi-Fi replay · December 28, 2026

This comparison isolates delivery and recording from the game engine. The [replay fixture](../scripts/benchmark/README.md#camera-recording-under-burst-delivery) cycled through the first 300 decoded pictures of the earlier Fold7 Vodka clip. It supplied a 512 × 512 viewfinder above a magenta panel at a controlled 25 Hz. The source timestamps came from the fixture. Both phones recorded simultaneously through the router over pinned Android HTTPS, with verified WLAN routes, wireless ADB on Fold7, USB on REDMAGIC and no ADB forwarding. The two streams began at different times. This was a replay of recorded game footage, with no running game or GPU capture in the measurement.

Each stage used two approximately 12-second trials of each pattern. **Even** delivered one JPEG every 40 ms. **Burst** released six together every 240 ms on the loopback side of the relay. The burst test deliberately stressed the relay as well as the Android app. The control and final stages ran even, burst, burst, even. The Android-only stage reversed the order. The stages ran consecutively. Uncontrolled Wi-Fi conditions could change between them.

| Recording path | Input | Fold7 FPS, two trials | REDMAGIC FPS, two trials | Gaps over 250 ms across both phones |
| --- | --- | ---: | ---: | ---: |
| Previous recorder and relay | Even | 11.81 / 11.92 | 10.59 / 12.27 | 40 |
| Previous recorder and relay | Burst | 4.23 / 4.14 | 4.18 / 4.16 | 67 |
| New recorder only | Even | 23.77 / 24.49 | 24.68 / 21.40 | 3 |
| New recorder only | Burst | 8.27 / 8.17 | 8.27 / 8.53 | 0 |
| New recorder and relay | Even | 24.99 / 24.99 | 24.95 / 25.01 | 0 |
| New recorder and relay | Burst | 24.92 / 24.75 | 25.00 / 24.73 | 0 |

With just the Android change, each phone received 102 pictures in its first burst trial. Neither reported recorder overflow. With both changes the counts reached 306 and 304. The control used the preview app built from `1e890ab`. All handset tests used separate debug preview packages. The final trial relay included the new delivery code. The signed APK and final packages were built and checked separately.

The final continuous test alternated 10 seconds of even delivery and 10 seconds of burst delivery six times without stopping. We checked the network route and relay connection after each interval.

| Phone | Duration | Frames | FPS | Median / p95 interval | Largest interval | Recorder queue overflow |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | 120.82 s | 3,020 | 25.00 | 40 / 40 ms | 56.88 ms | 0 |
| REDMAGIC 9 Pro | 120.86 s | 3,017 | 24.96 | 40 / 40 ms | 200 ms | 0 |

FFmpeg decoded all 10,842 frames in the [26 recordings](clip-cadence.csv). Each file had one silent H.264 track, a first keyframe, increasing timestamps and visible changes. The largest mean absolute error between a 32 × 32 decoded thumbnail and its closest reference was 1.39 on a 0–255 scale. The motion check detects broad image errors but cannot distinguish nearly identical source positions. Matching SHA-256 hashes verified each file after transfer.

These results show that delayed delivery had been costing the recorder genuine source pictures. They do not establish live game capture cadence, battery cost, or preview responsiveness under the new relay policy. Repeat the paired test in free roam with host publication timestamps and frame counts before release.

The signed 1.0.0 preview APK (version code 20, SHA-256 `865a602a3008fb18b67ced43f8495deeb71804ab7eda4a0a93f099b6598a3a0f`) passed the disposable Android 16 emulator test. Manual stop produced 27 frames, a route change 26 and backgrounding 24. The timed fixture kept 80 ms intervals after the initial picture. The older tagged stream without timing also recorded, and the untagged stream was rejected. The emulator logged an unavailable NVIDIA decoder during review. The player displayed the expected picture, reached replay and all three MP4s passed independent FFmpeg decoding.
