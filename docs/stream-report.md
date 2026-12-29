# Android stream report verification

In **Share to game**, choose the required transport before granting screen capture. Select a single app, then return to iFruit after the trial. If the session has ended, use **Share to game → Last stream**. Read [the measurement definitions](../android/README.md#measure-a-sharing-session) before comparing values.

## Delivery gaps in build 53

[Compare the Android and game response clocks](delivery.md) when a slow reply appears in the session totals. The new measurements cover encrypted UDP bursts on updated relays. Previous builds recorded feedback alone.

## Battery comparison on physical phones

The [moving replay study](playback-charge.md) compares Android sharing with local playback in PengVIn and Vodka. It separates charge recorded by the phone from sampled current. Both phones reported battery operation. A flat or infrequently updated gauge can still make a session too short to measure.

## UDP recovery in build 45

The [controlled interruption study](fallback-45.md) used the actual **Last stream** dialog on the Fold7 and REDMAGIC. Each report identified a recovered packet, a switch to TCP and a full send queue. The test preview intentionally supplied the zero-write results. Other send exceptions take a separate reporting path.

## Session feedback in build 40

**Last stream → Session** reports the longest measured acceptance wait and how many exceeded 250 ms for each transport. A slow reply may reflect time spent waiting to read it on the handset. See the [eight Wi-Fi trials](feedback.md) for the first keyframe, regular delivery and the limits of these measurements. The [in-game study](startup.md) compares those replies with observations of the Android tile.

## Physical device exercise

Both handsets used a separate 0.9.0 preview package in an isolated PengVIn game session. The preview used the application reporting code with no per-frame log instrumentation. We exercised the in-game Android tile with the moving [Parkrun replay](camera-latency.md). Each device used the router WLAN and had no ADB forward or reverse mappings. The REDMAGIC used USB instrumentation. Fold7 used wireless ADB. These are short functional checks, not controlled speed comparisons.

Each row is the report read from the Android UI after single-app capture ended. The last two columns give median and p95 in milliseconds. For H.264 the feedback column covers video only. The final row covers JPEG. Timings in those columns use the latest 256 samples. Counts and average payload cover the session.

| Handset | Policy | Observed motion path | Seconds | JPEG sent | H.264 sent | Mbit/s | Encoder | Feedback |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| REDMAGIC | Auto | Encrypted UDP | 13.4 | 5 | 324 | 1.75 | 17.1 / 20.9 | 34.5 / 67.5 |
| Fold7 | Auto | Encrypted UDP | 13.6 | 6 | 330 | 1.98 | 10.6 / 11.9 | 30.5 / 41.1 |
| REDMAGIC | TCP only | H.264 over TLS | 17.2 | 5 | 420 | 1.77 | 17.5 / 21.6 | 23.0 / 37.6 |
| Fold7 | H.264 disabled | JPEG over TLS | 17.2 | 341 | 0 | 14.09 | — | 31.6 / 43.6 |

The second session on each handset contained no stale UDP row. The JPEG-only report also contained no encoder times. In the forced modes, the desktop replay strip changed in-game, with 30 distinct decoded symbols from 30 observations on REDMAGIC and 26 from 30 on Fold7. These checks confirm changing content. They do not establish display latency. For synchronized measurements see the [frame-age study](flight-video.md) and the separate [Android touch response measurement](touch-response.md).

## Vodka follow-up with build 31

Both phones used a separate build 31 preview with the instrumented 0.9.0 Vodka host and relay from the [presentation study](swapchain.md). Each phone used a new pairing code from the in-game Android tile. The harness decoded the game image, checked the host and live certificate fingerprint, then passed the link to the preview. Each repeated redemption returned HTTP 403. This exercised link handling and confirmation without using the phones' camera scanners.

The router, ADB arrangement and moving replay were the same as in the presentation study. After single-app sharing stopped, **Last stream** reported these results for Auto. The encoder and feedback columns use the last 256 H.264 samples in ms, median / p95.

| Handset | Seconds | JPEG sent | Encrypted UDP H.264 sent | Mbit/s | Encoder | Feedback | Refresh replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| REDMAGIC | 26.1 | 5 | 643 | 1.73 | 17.6 / 20.5 | 32.1 / 67.9 | 2 |
| Fold7 | 26.2 | 5 | 648 | 1.85 | 10.6 / 12.0 | 30.9 / 38.4 | 0 |

Within these sessions, the relay assembled 579 pictures in 23.181 s on REDMAGIC and 577 in 23.090 s on Fold7. Four in-game desktop observations per phone showed successive replay timestamp advances of 5.770, 5.796 and 5.793 s on REDMAGIC and 5.764, 5.797 and 5.725 s on Fold7. These sparse samples establish motion. Feedback ends when the phone reads a reply. Both reports correctly say that display time is unknown.

The checks did not cover opening the report during whole-screen capture, physical folding, energy consumption or touch-to-visible latency. The later control-sheet HTTP timing expiry is covered by the transport fixture. The installed phone applications and live saves were left in place, and the temporary applications were removed.

## Upgrade check

A disposable Android 16 emulator paired the signed v0.8.0 app through the native relay, required explicit confirmation and kept the pairing after an in-place upgrade to the signed v0.9.0 build. The relay served the same APK as the package. The emulator used a local test connection. This check is separate from the physical Wi-Fi sessions.

## Battery report in build 39

Open **Share to game → Last stream** after stopping. **Whole phone battery** reports the change in a hardware gauge over the projection session. Use the same phone, brightness, screen, source motion, duration and network for comparisons. An equal-length run playing the same source without sharing is needed to estimate the extra cost of mirroring.

The app checks for external power and discharging status throughout the session. It reads the [Android battery counters](https://developer.android.com/reference/android/os/BatteryManager) at capture setup, about every ten seconds and at shutdown. No additional app permission is required. The video encoder and network threads do no battery sampling. Only the formatted result remains with the in-memory report after the service ends.

- A reading requires at least 60 seconds, at least two decreases and no increase or missing value in the chosen counter. The report prefers remaining energy in nWh divided by 1,000,000 for mWh. If that counter cannot be used, the report can show charge in µAh divided by 1,000 for mAh. Both use the starting value minus the ending value.
- A connected charger at any point, unknown power state or inadequate samples produce an explanation. A phone at its charging limit can still draw external power. An unchanged counter does not establish zero consumption.
- The duration includes capture setup. The upload duration begins with the first picture. Gauge resolution, delayed updates and other activity on the phone limit accuracy. This is a whole-device reading. Avoid comparing mAh between models.

### Physical handsets · December 28, 2026

Separate build 39 previews selected only the moving Parkrun replay in the Android app chooser. The desktop used the packaged Linux relay from build 38 and a local HTTP test receiver in place of the game plugin. We verified the WLAN routes and active connections. No ADB forwarding or reverse mappings were present on either phone. REDMAGIC used USB instrumentation and Fold7 used wireless ADB. The phones ran separately with hardware AVC enabled and transport set to Auto. These are powered functional tests with one run per phone.

| Device | Power | Sent video / received by fixture | Upload duration | Average payload | Video feedback median / p95 | Refresh replies | Longest receiver gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| REDMAGIC | USB, charging | 1,699 / 1,679 | 68.3 s | 0.96 Mbit/s | 36.3 / 410.0 ms | 17 | 314 ms |
| Fold7 | AC, charge limit | 1,704 / 1,704 | 68.3 s | 1.78 Mbit/s | 30.9 / 33.2 ms | 0 | 58 ms |

Both phones also sent five JPEG pictures. The video path was encrypted UDP. Feedback uses the last 256 acceptances. [Receiver timestamps and payload sizes](stream-39-arrivals.csv.gz) use milliseconds since the fixture accepted the start request. Receiver gaps cover successive AVC requests at the fixture across the entire stream, using host monotonic timestamps rounded to milliseconds. Sender and receiver counts differ if pictures are skipped, lost or rejected before forwarding. The REDMAGIC discrepancy alone cannot distinguish these causes. Seven REDMAGIC intervals exceeded 100 ms and 41 were 3 ms or less. Neither occurred on Fold7. The local package build overlapped part of the REDMAGIC test. No measurements here establish in-game display timing.

Both reports correctly identified external power and suppressed numeric consumption. The REDMAGIC charge counter fell from 5,384,000 to 5,380,000 µAh while USB charging. The Fold7 remained at 3,520,000 µAh. Neither change measures the energy used by the phone. Both preview applications and test grids were removed and the previous application lists verified.

### Regression coverage

[Counter tests](../android/tests/ShareBatteryTest.java) exercise both units with known numerical inputs. They cover missing and stationary gauges, upward jumps, short sessions, charger connection and unknown status. [Report tests](../android/tests/ShareStatsTest.java) check that completion freezes the result. Run `bash android/tests/run.sh` from the repository root.

The [Android 16 emulator test](../android/tests/share_emulator.py) used the signed build 39 APK bundled in the native relay. We verified a fresh install and a separate in-place upgrade after secure pairing on signed build 38. Both used the generated test grid, single-app projection, JPEG over TLS and an emulator-only reverse mapping. Briefly connecting simulated power during capture excluded the session even when both endpoints were unplugged. The next short session showed the one-minute minimum. The upgrade preserved pairing. This checks the app and its report lifecycle. The emulator cannot establish physical fuel gauge accuracy.
