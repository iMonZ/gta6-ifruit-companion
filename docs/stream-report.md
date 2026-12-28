# Android stream report verification

In **Share to game**, choose the required transport before granting screen capture. Select a single app, then return to iFruit after the trial. If the session has ended, use **Share to game → Last stream**. Read [the measurement definitions](../android/README.md#measure-a-sharing-session) before comparing values.

## Physical device exercise

Both handsets used a separate 0.9.0 preview package in an isolated PengVIn game session. The preview used the application reporting code with no per-frame log instrumentation. We exercised the in-game Android tile with the moving [Parkrun replay](camera-latency.md). Each device used the router WLAN and had no ADB forward or reverse mappings. The REDMAGIC used USB instrumentation. Fold7 used wireless ADB. These are short functional checks, not controlled speed comparisons.

Each row is the report read from the Android UI after single-app capture ended. The last two columns give median and p95 in milliseconds. For H.264 the feedback column covers video only. The final row covers JPEG. Timings in those columns use the latest 256 samples. Counts and average payload cover the session.

| Handset | Policy | Observed motion path | Seconds | JPEG sent | H.264 sent | Mbit/s | Encoder | Feedback |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| REDMAGIC | Auto | Encrypted UDP | 13.4 | 5 | 324 | 1.75 | 17.1 / 20.9 | 34.5 / 67.5 |
| Fold7 | Auto | Encrypted UDP | 13.6 | 6 | 330 | 1.98 | 10.6 / 11.9 | 30.5 / 41.1 |
| REDMAGIC | TCP only | H.264 over TLS | 17.2 | 5 | 420 | 1.77 | 17.5 / 21.6 | 23.0 / 37.6 |
| Fold7 | H.264 disabled | JPEG over TLS | 17.2 | 341 | 0 | 14.09 | — | 31.6 / 43.6 |

The second session on each handset contained no stale UDP row. The JPEG-only report also contained no encoder times. In the forced modes, the desktop replay strip changed in-game, with 30 distinct decoded symbols from 30 observations on REDMAGIC and 26 from 30 on Fold7. These checks confirm changing content. They do not establish display latency. For synchronized measurements see the [frame-age study](flight-video.md).

The physical tests verified the last-session report on PengVIn. They did not cover opening the report while a whole-screen capture remains active, Vodka reporting, physical folding, energy consumption or touch-to-visible latency. The later control-sheet HTTP timing expiry is covered by the transport fixture. The installed phone applications and live saves were left in place, and the temporary applications were removed.

## Upgrade check

A disposable Android 16 emulator paired the signed v0.8.0 app through the native relay, required explicit confirmation and kept the pairing after an in-place upgrade to the signed v0.9.0 build. The relay served the same APK as the package. The emulator used a local test connection. This check is separate from the physical Wi-Fi sessions.
