# Camera Pro gyro response and volume recording

Build 29 reduces the sudden speed change that build 28 produced around 0.75 rad/s. It also tracks a sustained 0.5 rad/s pan faster, at the cost of passing through more tremor at that speed. The results below cover the camera controls in the Android preview. They do not measure the time between moving a phone and seeing the game respond.

[Build 30](camera-gyro-30.md) follows up on moderate-speed shake and measures the response using the signed filter on both phones.

## What changed

The previous filter used the latest speed sample to choose how quickly to spend all pending rotation. Speed oscillating around the cutoff could repeatedly release a backlog. [Handset.Gyro](../android/src/com/gta6/ifruit/Handset.java) now estimates the signed velocity over time and splits each new angular change between a quick path and two smoothing stages. If both paths together exceed 106% of recent input speed, the filter can defer their overlap. Either path can finish on its own. The 6% figure refers to constant-speed starts in the tests. It is not a universal bound on arbitrary motion.

[Regression tests](../android/tests/HandsetTest.java) exercise both directions, speed changes, gaps, reset, settling, startup speed and tremor during a pan. Disabling **Stabilize gyro camera** still bypasses the filter. The gain setting and touch controls are unchanged.

## Controlled motion

The [JVM benchmark](../scripts/benchmark/README.md#gyro-filter-response) ran 145 cases per build at 50, 60, 90, 120 and 200 samples per second. Each case has two seconds of motion followed by one second at rest. All settled within 0.00001 rad of the requested angle. These are deterministic input signals. The table shows the 120 Hz cases.

| Input | Measure | Build 28 | Build 29 |
| --- | --- | ---: | ---: |
| 0.3 rad/s | Steady lag | 68.9 ms | 68.0 ms |
| 0.5 rad/s | Steady lag | 68.9 ms | 45.3 ms |
| 0.65 rad/s | Steady lag | 68.9 ms | 17.1 ms |
| 1.2 rad/s | Steady lag | 17.1 ms | 17.1 ms |
| Alternating 0.73 and 0.77 rad/s | RMS speed error | 0.4135 rad/s | 0.0039 rad/s |
| 8 Hz tremor at rest | RMS speed error | 0.0356 rad/s | 0.0293 rad/s |
| 8 Hz tremor at 0.5 rad/s | RMS speed error | 0.0356 rad/s | 0.0975 rad/s |
| 8 Hz tremor at 0.8 rad/s | RMS speed error | 0.3817 rad/s | 0.0931 rad/s |

Across sampling rates, the 0.5 rad/s steady lag fell from 63.5–70.5 ms to 37.6–47.7 ms. At 200 Hz, the 0.1 and 0.3 rad/s pans each added about 0.6 ms. During a 0.65 rad/s start at 120 Hz, peak speed rose from 0.650 to 0.689 rad/s. Hold and slow-pan results alone would conceal the moderate-pan tradeoff.

The [full measurements](camera-gyro.csv) use rad/s for input and output RMS speed error relative to the intended pan. Tremor is a cosine of amplitude 0.19 rad/s at 6, 8, 10 or 12 Hz. The alternating case uses 0.02 rad/s at half the sample rate. Steady lag is the mean angular error from 1 to 2 seconds divided by the intended pan speed. Zero denotes an inapplicable lag at rest. The two remaining-angle columns measure error when input stops and about 60 ms later, rounded to the nearest sample. Peak speed covers the whole run.

## Signed Android 16 emulator tests

The [handset test](../android/tests/handset_emulator.py) installed each signed APK in a separate disposable emulator. Each trial used both polarities of an 8 Hz signal and measured absolute travel in the commands received by the test server. The sustained pans lasted 720 ms at 0.3 rad/s with an expected magnitude of 388.8 counts.

| Build | Stabilized pans | 8 Hz stabilized | 8 Hz raw | Reduction within run |
| --- | ---: | ---: | ---: | ---: |
| 28 | −389.3 and +387.2 | 195.5 | 632.5 | 69.1% |
| 29 | −389.5 and +387.5 | 171.4 | 630.5 | 72.8% |

The emulator checks also covered idle input, stowing the camera and three locked calls. There was one run per packaged build, so timing variability matters. The [camera test](../android/tests/camera_emulator.py) passed volume control, held-key suppression, review, stale input rejection, route change and background save. The three videos decoded with 39, 27 and 24 frames. Host logs included a CUVID initialization warning and H.264 diagnostics during playback. The separate file decode checks passed.

## Two phones over Wi-Fi

An isolated build 29 preview logged relative gyro changes, callback times, accepted key events and recorder label changes. The signed package excludes these probes. Both phones paired with the same isolated test relay over the normal router, with no ADB forwarding or reverse mappings on either phone. The Fold7 used wireless ADB and the REDMAGIC used USB for instrumentation. Both simultaneously viewed the same 300-frame [replay](../scripts/benchmark/clip_source.py) of moving PengVIn game footage at a target of 24 fps. The source does not react to camera input. No controlled hand-held pan was measured.

Each phone had **Use volume down for video instead** enabled in setup. Android input injected three pairs of volume-down presses per handset. Media volume stayed unchanged. All six clips decoded with motion. Every file had gaps longer than 250 ms. The longest was 708 ms on Fold7 and 750 ms on REDMAGIC. See the [individual key and recording measurements](camera-gyro-recordings.csv).

| Interval in Android uptime | Fold7 range | REDMAGIC range |
| --- | ---: | ---: |
| Injected down timestamp to app handling, both actions | 152–164 ms | 153–159 ms |
| App handling to Starting | 2–4 ms | 8–14 ms |
| App handling to active recording label | 46–50 ms | 95–98 ms |
| Stop handling to Saving | 0–2 ms | 1–3 ms |
| Stop handling to Record available | 79–104 ms | 183–234 ms |

The long first interval precedes the app handler. This experiment cannot assign it to a mechanical key, the OS or injection. Label changes measure UI state updates before physical display. Recording duration follows the received source timestamps. The files span 10.73–12.67 seconds. The signed camera emulator test ran concurrently during the first take.

### Sensor replay

The lab collected relative, tilt-weighted yaw and pitch deltas from each preview and removed overlapping samples from repeated log reads. The same inputs went through each build's Java filter offline. The replay used default gain, a 16 ms send interval and the app's 0.05-count per-axis threshold, using the logged callback clock from the first sample. The figures estimate movement before network submission. Raw and filtered travel sum vector magnitudes before batching. The last column sums travel after batching and thresholding.

| Device | Samples | Duration | Raw counts | Filtered counts, 28 → 29 | Estimated sent counts, 28 → 29 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fold7 | 3,341 | 71.63 s | 147.25 | 56.53 → 55.05 | 7.620 → 7.635 |
| REDMAGIC | 4,535 | 86.62 s | 290.04 | 71.82 → 65.99 | 3.424 → 2.654 |

Fold7 movement after batching was effectively unchanged. These low-motion traces are unsuitable for judging hand-held pans. A controlled hand-held comparison in both games, physical button timing, and better recording continuity are still needed. Both preview installations and their verified test movies were removed from the phones. The existing apps and saves were preserved.
