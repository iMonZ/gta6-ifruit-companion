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
