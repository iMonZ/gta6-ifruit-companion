# Camera Pro stabilization during a pan

Build 30 addresses the extra tremor seen at moderate speed in [build 29](camera-gyro.md). At a simulated 0.5 rad/s with 8 Hz shake, the new filter reduced RMS speed error by about 71% on each phone's input trace. The check includes measured sensor noise and timing with artificial motion added. It cannot establish how the camera feels in a player's hand.

## Using the camera

Keep **Stabilize gyro camera** enabled in **Setup**. To reduce how far a small hand movement turns the camera, tap the gear next to **Gyro**, move the sensitivity slider down from its default of 2× and tap **OK**. The button reports the saved sensitivity. To aim with touch alone, turn **Gyro** off and drag on the viewfinder. Recording and volume controls still work independently of gyro aiming.

## Filter changes

[Handset.Gyro](../android/src/com/gta6/ifruit/Handset.java) estimates the sustained turn separately from the faster variations. Two consecutive samples in agreement can speed up the estimate. Recent increases and decreases in the rotation rate raise the threshold for a change. The filter sends only the part of new rotation that agrees with the sustained turn through the quick path. A fast flick can still use that path on its first sample. Both paths preserve the input angle as they settle.

The [JVM tests](../android/tests/HandsetTest.java) check the response to short pans and reversals, the final angle, and shaking hands during a turn in either direction. A separate regression uses uneven sample spacing with strong 6 Hz shake. The earlier candidate failed that test at 90 Hz and regressed in five of the measured replay cases. The final revision passed at 47, 52, 90 and 120 Hz. Both candidates were private builds. The final build 30 APK has SHA-256 `f7940830c69802f5fe9b797f29d553ff71f58ef98a72606868b2d529d11e62dd`.

## Phone measurements

The [trace benchmark](../scripts/benchmark/README.md#replay-an-input-trace) ran inside Android Runtime on Fold7 and REDMAGIC, using the filter from each signed APK. The test DEX contained only the benchmark classes. Each phone replayed its own [low-motion sample stream](camera-gyro.md#sensor-replay). The test used ADB to supply data over standard input and retrieve results. It did not install an app, open a game, use a forwarding rule, or capture new hand movement. Temporary files were removed from both phones and the app lists matched their pre-test state.

| Pan at 8 Hz disturbance | Fold7 build 29 | Fold7 build 30 | REDMAGIC build 29 | REDMAGIC build 30 |
| --- | ---: | ---: | ---: | ---: |
| 0.30 rad/s | 0.03031 | 0.03031 | 0.03001 | 0.03001 |
| 0.50 rad/s | 0.11029 | 0.03203 | 0.10789 | 0.03130 |
| 0.65 rad/s | 0.10248 | 0.05839 | 0.10194 | 0.05771 |
| 0.80 rad/s | 0.09216 | 0.07067 | 0.09225 | 0.07056 |

The table gives RMS speed error in rad/s for a disturbance of amplitude 0.19 rad/s. Each condition used 23 full windows on Fold7 and 28 on REDMAGIC. For each three-second window the test adds two seconds of known motion to relative yaw and then feeds zero movement for one second. Direction alternates and the disturbance phase advances by 45° between windows. The test weights squared speed error by elapsed time from one to two seconds. It checks remaining rotation after settling.

The [complete table](camera-gyro-trace.csv) contains 69 conditions per phone per build. Of 138 paired conditions, RMS error decreased in 120 and stayed the same in 18 at six decimal places. The largest final angle error for build 30 was below 0.00000006 rad. All 276 output rows matched the desktop JVM results at the displayed precision. These are repeated uses of two input traces, including conditions used for tuning. They are not independent physical trials. The raw sensor traces stay private.

## Timing and tradeoffs

The [fixed-rate results](camera-gyro-30.csv) use the same 145 signals as the [earlier measurements](camera-gyro.csv). At 120 samples/s, steady lag for the 0.5 rad/s pan remained 45.3 ms. About 60 ms after stopping, remaining rotation increased from 0.00708 to 0.00822 rad. With 8 Hz shake at 0.65 rad/s, estimated lag increased from 18.7 to 21.9 ms. These measurements cover the filter alone.

The [signed handset suite](../android/tests/handset_emulator.py) also drove the Android 16 emulator's gyroscope. The simulated speed alternated by ±0.15 rad/s around a pan of +0.5 or −0.5 rad/s. Each direction lasted three seconds. The test estimated the 8 Hz component from received camera commands during the middle two seconds, including batching and delivery variation.

| Signed APK | Positive pan, stabilized | Negative pan, stabilized | Positive pan, raw | Negative pan, raw |
| --- | ---: | ---: | ---: | ---: |
| 29 | 0.1154 | 0.1243 | 0.1659 | 0.1879 |
| 30 | 0.0198 | 0.0347 | 0.1345 | 0.1515 |

These are amplitudes in rad/s, distinct from the RMS errors above. There were 44–45 commands per window. In the separate shake-only test, total stabilized travel went from 169.5 of 637.3 counts to 176.8 of 617.7 counts. The raw controls varied, and each package ran once. This is insufficient evidence of an improvement at rest. The stabilized steady pans measured −389.5 and +387.6 counts on build 30 against an expected magnitude of 388.8.

Physical hand-held tests, end-to-end motion-to-picture timing and recording continuity remain open. This change does not address network gaps or GPU scheduling.
