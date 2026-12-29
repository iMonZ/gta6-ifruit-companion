# Camera Pro handheld stabilization in build 50

With **Stabilize gyro camera** enabled, build 50 smooths small alternating movements while a player holds a shot. The extra smoothing fades as motion increases. A decaying peak over the preceding samples keeps it from switching on immediately after a fast turn. An uninterrupted slow turn from rest passes through the existing filter unchanged. The added stage defers up to 0.0015 rad per axis and releases that angle gradually, even when the next samples are zero. Losing the sensor stream or pausing clears the filter.

## What changed on the phones

One person followed the [29-second guided trial](../scripts/benchmark/README.md#record-a-guided-handheld-motion-trial) once per phone. They held still, panned in both directions, tilted up and returned to level. The separate test app had no permissions and used the same rotation math and filter as build 49. It saved only relative motion and timing data. No handset camera or microphone was involved. The test app was removed from both devices. The existing companion installations were left in place.

The table gives root mean square angular speed in rad/s for the two longer holds combined. Lower means less movement sent on to the next processing stage. The reduction is relative to build 49.

| Device | All samples | Long hold samples | Raw | Build 49 | Build 50 | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | 1,352 | 184 | 0.053853 | 0.022472 | 0.014912 | 33.6% |
| REDMAGIC 9 Pro | 1,513 | 206 | 0.075345 | 0.036057 | 0.031164 | 13.6% |

The [aggregate results](camera-motion-50.csv) also show total travel. During the long holds this fell from 3.94° to 2.61° on Fold7 and from 6.88° to 5.56° on REDMAGIC. Some turns continued past the cue to stop. In a second check covering the end of **all seven** holds, the reductions in RMS speed were much smaller at 3.3% and 2.2%. For samples above 0.4 rad/s after the countdown, total travel increased by less than 0.03% on each phone. The largest separation between the two filters' integrated yaw and pitch across either full trace was 0.122°.

### How to interpret the comparison

- We used both traces during development. These are paired replays on the tuning data. New trials with other people and different grips could give different results.
- The long holds use sample times from 3.50 to 5.85 and 27.25 to 28.85 seconds from Start. We chose these windows after looking at the traces to allow time for the previous move to settle. The second check uses 750 to 100 ms before each hold ends. The two analyses overlap. The countdown runs through the filters before scoring.
- [GyroMotion](../scripts/benchmark/GyroMotion.java) computes speed from both angular changes and the actual sensor interval. It weights squared speed by elapsed time. Travel sums the length of each two-axis step. The maximum offset in the CSV compares accumulated changes against the original on-device build 49 output across the whole trial. Tilt weighting stayed at 1 throughout both trials.
- Each phone replayed its own input through builds 49 and 50 in Android Runtime. Only benchmark classes were in the test DEX. The filter came from each signed APK on the classpath. The baseline reproduced every recorded sample within 0.0000001 rad. The aggregate rows from both phones matched the host replay at the displayed precision. We verified the temporary files by hash, removed them and checked the companion package lists. The private raw files stay outside the repository.
- The phone replays end before sensitivity, batching and delivery. The game controllers apply their own limits and thresholds. A lower sensor result does not establish a corresponding reduction in picture movement. Neither game was run in this comparison. The [subsequent in-game comparison](camera-motion-51.md) found a regression on Vodka and tested a fix in build 51.

## Regression checks

The [fixed response benchmark](../scripts/benchmark/GyroResponse.java) ran 145 cases per APK on each phone. All 125 cases with a deliberate turn matched build 49 at six decimal places across every output column. All 20 simulated shake-only cases had lower output RMS. The tradeoff is a small settling delay. Around 60 ms after the shake stopped, absolute remaining rotation increased by up to 0.000632 rad (0.036°). All cases settled to within 0.00001 rad of the requested angle after a second.

The new [unit test](../android/tests/HandsetTest.java) catches the previous small-motion response at 6 Hz. It also checks slow adjustments in both directions, recovery after a sample gap and final angle. An earlier candidate smoothed starts too aggressively and failed the pan speed check.

In a separate [signed Android 16 emulator test](../android/tests/handset_emulator.py), the native relay received 165.4 counts of horizontal travel with stabilization on and 631.1 off during simulated 8 Hz shake. Steady pans with stabilization measured −389.5 and +387.6 counts against an expected magnitude of 388.8. This run compared the two settings of build 50. The test now scrolls to reach the setting in Setup.

A fresh run of the guided trial app in a separate Android 16 emulator collected 1,448 samples including two simulated turns. The host JVM running the build 50 filter reproduced the capture. Negative checks rejected truncated data, a missing sample and a mismatched filter.

The signed build 50 APK has SHA-256 `1fc5f5ccdf2bb90c5e47fe85097b52cdd7347470065533c2fbf957d5e13ca714`.
