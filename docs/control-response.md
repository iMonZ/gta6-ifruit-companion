# Android Camera controls and the returning picture

This baseline predates [Vodka portrait tagging and the desktop control runs](control-routes.md).

## What the numbers mean

A tap traveled from a Fold7 to the game. The game changed the in-game phone, and the Fold7 decoded and drew the new picture. This complements the [opposite direction](touch-response.md), where Android shares its screen with the game.

**Draw** ends when the app issues the bitmap draw on the Android canvas. **Commit** ends at the frame commit callback for that traversal. Both are app measurements. The tap starts at Android's input event timestamp. Starting the shell command, physical finger detection, display scanout and pixel response are outside this measurement. A first viewfinder picture may still be part of the transition into Camera.

## Fold7 results in milliseconds

**Opening Camera took about three tenths of a second on both games.** The app drew the returned image a median of 5 ms after receiving the decoded bitmap on PengVIn and 6 ms after on Vodka. Most of the wait occurred earlier. The probe cannot separate game input handling, rendering, JPEG encoding, Wi-Fi delivery and decoding within that earlier interval.

| Game and tap | Taps | Status median | Decoded median | Draw median / p95 | Longest draw | Commit median / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn open | 20 | 252 | 305.5 | 311 / 347 | 390 | 320.5 / 352 |
| PengVIn exit to a tagged phone picture | 20 | 134.5 | 159 | 165 / 188 | 192 | 166.5 / 190 |
| Vodka open | 20 | 235 | 288.5 | 290.5 / 341 | 350 | 293.5 / 344 |
| Vodka exit to an untagged picture | 20 | 240.5 | 242 | 248.5 / 316 | 367 | 252.5 / 319 |

All columns start at touch down. The Android activity received the tap after a median of 1 ms in each group. Each p95 is the 19th of 20 sorted values. The per-tap differences above were computed before taking medians. Subtracting the table columns can give different results.

- The two consecutive sets of ten openings gave draw medians of 309.5 and 315.5 ms on PengVIn and 291.5 and 290.5 ms on Vodka. The corresponding exit medians were 165.5 and 161 ms on PengVIn and 241 and 260 ms on Vodka.
- Every opening had an updated camera status before the draw. The median interval between those events was 58.5 ms on PengVIn and 58 ms on Vodka. On six Vodka exits the draw came **before** the status update. Status alone cannot measure when a picture returns.
- All 80 measured taps produced a draw and a commit callback. A local viewer independently received 1,019 timed camera pictures on the measured PengVIn camera routes and 1,659 on Vodka. These counts describe the observer stream. They do not count pictures delivered to Android.
- Two PengVIn pilot pairs and one Vodka pilot pair established control positions and tagging. Both games had one preflight stop before any measured tap in that attempt. PengVIn had one standby TCP connection where the harness initially expected two. Vodka briefly failed a combined game and viewer readiness check before the second set. We rechecked readiness. The last 40 recorded touch-down events per game matched the 40 analyzed timestamps exactly. No measured tap was dropped.

See the [per-tap data](control-events.csv), [summary](control-summary.csv), [numeric traces](control-traces.json) and [reproduction steps](../scripts/benchmark/README.md#native-android-controls-and-returning-game-pictures).

## Method and limits

- We tested the 1080 × 2520 cover display on a Fold7 running Android 17, December 28–29, 2026. The PC and phone used the existing router Wi-Fi. The game started its packaged native relay, and we paired the test app with the encrypted Android QR. Wireless ADB supplied the input commands and timing logs. We checked the Wi-Fi route and active TCP peers on the Android port. The ADB forward and reverse lists were empty.
- We used a separate build 51 instrumentation preview with the production input and picture paths. Only the preview logs these events. The [probe](../scripts/benchmark/build_control_probe.py) adds no permissions. It timestamps the tap, status update, decoded bitmap, draw and commit in Android uptime milliseconds. No clock matching to the PC is required.
- We used one isolated launch per game, PengVIn 0.3.3 on Linux first, then stock Vodka 0.9.0-rc.2 with VISE under Proton Experimental. We checked the [game executables](camera-motion-51.md#verification-and-limits), active relay or mapped plugin, and the packaged files. Plugin SHA-256 prefixes were `9aacae5ec06d487a` and `dafa3437421ed3c4`. The temporary APK prefix was `08c7208d54a752bc`.
- With the character on foot, we woke the phone as needed and issued Android input taps at the Camera icon and the native Exit button. The handset and game had to be ready before each measured tap. The observer checked game status before and after each action. A separate local viewer recorded numeric JPEG route and timing markers in RAM. The shared camera target was enabled with only one secure handset viewer.
- PengVIn identifies each returned screen. Vodka identifies Camera pictures, but uses zero on ordinary pictures. Its Exit sample ends at the first untagged bitmap following that camera generation. We checked the matching game status separately. This identifies leaving Camera. It cannot establish a particular destination screen. The independent viewer's untagged group can also include a subsequent wake. No desktop image content was used to identify a menu.
- Each set used the same scene and handset within a launch. Wireless conditions, scene content, game timing and the order of the runs can affect the comparison. We did not repeat on native Windows or REDMAGIC. The REDMAGIC was locked. An emulator or the shipping APK may behave differently.
- The test preview was removed after each game. We compared existing Android package paths and movie lists, restored both isolated game profiles and plugins and checked all 108 original save hashes. The local model was paused for gameplay and healthy again after cleanup.

The [later REDMAGIC repeat](control-redmagic.md) checks both tagged return paths and compares the phone draw against a simultaneous desktop viewer.
