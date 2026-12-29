# Camera Pro stabilization in game · build 51

Build 51 reduced visible movement during held shots in PengVIn. In Vodka the earlier REDMAGIC regression disappeared, but the evidence is too weak to claim a visible improvement. Leave **Stabilize gyro camera** enabled for this change. The usual sensitivity slider still applies.

## Measured picture travel

Each cell gives the average total distance that tracked features moved across the two holds combined, in pixels on the 512 × 512 game viewfinder. The two holds last 3.95 seconds in total. We repeated each pair four times, alternating the order of builds. Lower travel indicates a steadier shot when the subject stays still.

| Game | Recorded phone input | Build 49 | Build 51 | Reduction | Rounds with less travel |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 30.97 px | 22.60 px | 27.0% | 4 of 4 |
| PengVIn | REDMAGIC 9 Pro | 51.21 px | 45.31 px | 11.5% | 4 of 4 |
| Vodka | Fold7 | 0.91 px | 0.74 px | 19.0% | 3 of 4 |
| Vodka | REDMAGIC 9 Pro | 4.44 px | 4.36 px | 1.8% | 2 of 4 |

On PengVIn the reductions stayed between 27.0% and 28.3% for Fold7 and between 9.6% and 11.5% for REDMAGIC when we shifted the scoring boundaries. On Vodka, no-input travel averaged 0.193 px/s, or about 0.76 px over the same duration. That puts the Fold7 result near the measurement floor. REDMAGIC's first hold averaged 4.03 px on build 49 and 4.01 px on build 51, with each build ahead twice.

## The runners respond differently to a steady turn

We sent a constant horizontal movement at 50 commands per second for one second in each direction, then repeated in reverse order. The table shows median horizontal picture speed in the expected direction. The first three Vodka rows are within the range of the no-input controls.

| Input counts/s | PengVIn px/s | Vodka px/s |
| ---: | ---: | ---: |
| 25 | 7.02 | −0.04 |
| 50 | 9.87 | 0.08 |
| 75 | 11.43 | −0.10 |
| 100 | 13.45 | 0.50 |
| 125 | 16.95 | 4.96 |
| 150 | 18.63 | 15.86 |
| 200 | 24.99 | 72.43 |
| 300 | 40.27 | 387.27 |

[PengVIn](../pengvin/ifruit-companion/src/camera.rs) accumulates input between ticks and compensates for the game's stick dead zone. The tested Vodka plugin scaled the latest command by its interval and held it for up to 45 ms. One sensitivity multiplier cannot match these two response curves. The launches also differ in scene framing and frame rate. The [follow-up desktop comparison](camera-response.md) tests a time-based stick response in Vodka against slow and fast pans, reversals and stops. The Android app stays on build 51.

## Why the cap matters

The [initial sensor comparison](camera-motion-50.md) showed less RMS motion on both phones. In the first in-game comparison, build 50 also reduced picture travel on PengVIn. Vodka showed a different result. On the first REDMAGIC hold, the image moved farther with build 50 in all four repeats. The two holds together averaged 5.18 px, up from 4.65 px.

A short acceleration in that first hold exposed a problem with returning deferred movement. One vertical command grew from 3.53 counts to 3.88 counts in magnitude. The filter was adding a fraction of an earlier movement to a new peak. [Build 51](../android/src/com/gta6/ifruit/Handset.java) limits that sum to the larger of the current step and the amount the filter would release at rest. Any overlap stays in the filter. This retains the existing 1.5 mrad limit per axis and lets the angle settle when input returns to zero.

The new [regression test](../android/tests/HandsetTest.java) accelerates from small alternating changes to a steady 0.12 rad/s. The previous build exceeded that speed. The new build passed the speed and final angle checks. Both phones ran the signed build 51 filter through Android Runtime. The 125 controlled cases with deliberate motion matched build 49 at the reported precision. In the two original long holds, build 51 measured 0.014697 rad/s RMS on Fold7 and 0.030667 on REDMAGIC. The APK SHA-256 is `ba26e79f1c5b5414e8cf46da176722a72beb58089638302895f36b5c67403c02`.

## How we tested

- We used the packaged Linux PengVIn plugin and the stock Vodka VISE plugin under Proton, each with a private game profile, frame generation off and the same starting save. Vodka used the [reference queue settings](swapchain.md). The player left the truck and aimed at its side. The truck's position in the view differed slightly across launches. No handheld footage or game assets are distributed with the results.
- The desktop plugin and relay stayed on the build 50 package for all comparisons. Only the Android filter output varied. Each filter ran on the full original recording before we cut out the two hold intervals. A local client replayed those commands at their sensor intervals through the normal look endpoint. It used the default gain, the app's small-command cutoff and two-decimal coordinates. We captured the game's actual 512 × 512 camera pictures from the local relay in RAM. This isolates game response. It excludes the phone's live command queue, wireless delivery, Android playback, screen presentation and recording.
- The two windows were 3.50–5.85 s and 27.25–28.85 s from Start. We tested each twice in each build order, reversing phone order between rounds. There were 32 hold trials, five no-input controls and two opposite control pans per comparison. Each pan sent six counts per step at 50 Hz for 1.2 seconds. PengVIn used a fresh launch for the second comparison. Vodka stayed in the same session. Each candidate has its own build 49 baseline. An early PengVIn observer stopped before the first control pan. We restarted the observer and collected the complete comparison from the beginning.
- [The picture tracker](../scripts/benchmark/gyro_picture.py) measures frame-to-frame motion with Lucas–Kanade optical flow. It tracks up to 240 corners outside the fixed focus brackets and edges, rejects tracks with a round-trip error of 0.6 px or more, then sums the lengths of the median translations. Total travel includes slow drift and normal game movement. It can miss motion between frames. The reported values include the background movement measured in the controls.
- The primary window starts and ends 50 ms after the corresponding input boundaries. We repeated scoring with offsets of 0 and 100 ms. The offsets test sensitivity to the choice of boundaries. They are not latency estimates. All trials here reuse two recordings from one person. Four repeats measure game and timing variability, with no independent estimate of differences between people.

See the [replay procedure](../scripts/benchmark/README.md#measure-game-picture-movement-during-gyro-replay) and [individual measurements](camera-motion-51.csv). Labels for a hold identify phone, interval (0 or 1), build and round (0–3). Labels for a speed test identify counts per second, direction and repetition.

## Verification and limits

The 226 primary windows contain 13,471 pictures. Every scored window had a stable camera route, increasing publication timestamps and complete JPEG files. The largest observed gap was 99.06 ms and the smallest number of consistent tracks was 131. The longest dispatch delay was 1.99 ms. The two alternative scoring offsets reuse the same inputs and pictures. They add 312 rows to the CSV, with no additional independent trials.

To reproduce the table, select `49_vs_51` and `delay_ms=50`, sum `path_px` across both intervals and divide by four rounds for each phone, runner and build. For `speed_test` pan rows, use the median of `-direction × dx_px × 1000 / elapsed_ms` at each speed. Values close to zero can change sign as features drift.

The Android 16 emulator separately ran the signed build 51 app and native relay. Total horizontal travel during simulated 8 Hz shake was 118.4 counts with stabilization and 624.9 without it. Steady pans produced −389.4 and +387.5 counts against an expected magnitude of 388.8. Those measurements cover the command path with virtual sensors. They do not establish a change in latency or battery life.

The test used PengVIn executable SHA-256 `ec01895e575d5a5e7319b9360fdb6142398cb2254beaef89c0a8cb18f9e28faf` and Vodka executable SHA-256 `15df4824b8451fc75212da390316c91529d7ffc4aea17f96cdf0367e9f4b7ccb` with VISE 0.9.8. These measurements do not qualify other runners.
