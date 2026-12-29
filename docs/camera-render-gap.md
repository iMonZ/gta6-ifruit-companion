# Camera recording across short game stalls

**A rendering pause can interrupt a video even when Camera stays open in the game.** The updated VISE plugin keeps the same Camera screen ID through a brief gap if the game still shows the viewfinder. The recording can continue. Motion during the pause is still missing.

This update is in the PC plugin. Keep the current Android build and pairing. Close the game before using the [VISE installer](../vodka/asi/INSTALL.md). The tested hosts were stock Vodka 0.9.0-rc.2 and experimental Bogdy VIctory AMD fac3da1a with VISE 0.9.8 under Proton Experimental.

## Why the recording ended

In the [first-launch study](vise-startup.md#starting-with-empty-caches), the first Camera opening on each empty-cache run changed screen ID after three pictures. A Bogdy game log included a 399 ms frame interval during the transition. The visibility check expired after 350 ms without a draw of the phone surface. An ID change ends an Android recording so that another screen cannot become part of the movie.

We added timing logs to a private copy of the previous plugin and repeated the opening on Bogdy. A 260 ms game tick interval left the last phone draw 278 ms old. Camera stayed active. With a deliberate pause, a 479 ms interval also preserved the recording because a new draw arrived **before** the game checked visibility. The draw was only 9 ms old.

In a three-pause trial, the second pause produced a 470 ms interval. The phone draw was 458 ms old. The game still reported the Camera indicator, focus and an active viewer. The old plugin switched to hidden for 27 ms, then assigned another ID. The Fold7 received the hidden state and finished the recording automatically 2.428 seconds after Record. The movie contained 1.970 seconds of pictures. This reproduces a mechanism for the interruption. The two original first launches had no equivalent game tick trace.

## What the plugin keeps

- A normal phone screen still expires after 350 ms without a draw. Opening Camera still needs the usual viewfinder confirmation.
- From 350 through 599 ms, an existing Camera ID can survive while the game positively reports the viewfinder, the window has focus, a viewer remains and the phone is neither stowing nor shutting down. Input is released and new GPU capture requests are withheld for that interval.
- A new draw restores normal capture. With no draw at 600 ms the exception expires. A missing HUD reading cannot extend it. A real [Camera exit](vodka-control.md) still retires the ID. The timer always measures from the last draw, so repeated checks cannot extend it.
- The standalone source kit retains the renderer’s own visibility decision. PengVIn does not use this VISE check.

## Live Wi-Fi results

Both phones reached the requested Stop on every trial with the updated plugin. Each of the four single-phone trials included three deliberate pauses. The first and repeat openings used two phones at once and had no deliberate pauses.

| Game and phone | First opening, together | Three pauses, alone | Repeat opening, together |
| --- | ---: | ---: | ---: |
| Stock Vodka · Fold7 | 5.73 s | 6.01 s | 5.65 s |
| Stock Vodka · REDMAGIC 9 Pro | 5.84 s | 5.99 s | 5.56 s |
| Bogdy · Fold7 | 5.21 s | 6.03 s | 5.99 s |
| Bogdy · REDMAGIC 9 Pro | 5.23 s | 6.01 s | 6.02 s |

**Build 58 recording length.** See the [manual Stop follow-up](camera-phone-stop.md) for later Android builds. All 12 updated movies played and contained changing pictures. The recorder reported zero overflows. On the first Bogdy opening both phones saw about 5.2 seconds of source timestamps during six seconds of recording. The desktop subscriber saw a 455 ms gap on the same ID and Bogdy reported a 408 ms frame interval. On stock Vodka the second paired recordings fell short by 0.35 and 0.44 seconds despite maximum gaps under 115 ms within the saved movies. These observations warrant checking delivery near Stop with multiple viewers. They cannot locate the delay or predict its frequency.

The four interrupted videos still had three gaps over 250 ms apiece. The largest was 555 ms. This fix preserves the recording session through the stall without filling in missing pictures. Across eight deliberate exits, all eight returned a portrait on a new ID and rejected the old ID. The desktop received those portraits 175–223 ms after Exit. We skipped a Bogdy wake that showed a different screen and reopened the phone before tapping Camera.

## How to check it

1. Use separate runner profiles with copied saves. These runs started with empty game and graphics caches on an RX 7900 XTX, retail 1.0.2.1, a 1920 × 1080 headless Sway session and frame generation off. Verify the loaded ASI path and hash. The reference instrumented the sources at `810e001`. The packaged plugin tested here had SHA-256 prefix `4ae8ac5958c8f35d`.
2. Enter free roam on foot. Verify a live, touchable phone grid and the Camera icon. Pair the phones over router Wi-Fi using the secure Android endpoint. Verify the WLAN routes, established phone connections and empty ADB forward and reverse lists. Keep a local subscriber for the screen IDs and JPEG arrival times.
3. For repeatable timing we used separately signed Android build 58 previews based on the [control probe](../scripts/benchmark/build_control_probe.py). The private test triggered the normal Record button once on the first recordable displayed route and requested Stop six seconds later if still recording. It logged the route, draw, commit, Record and finish events. No handset cameras, microphones or extra PC copies were used.
4. Record the first opening on both phones together, then test each phone separately. For the interrupted trials briefly suspend **only the isolated game service**, including its relay, for 430 ms three times, starting about 850 ms after the first timed picture. Allow at least 400 ms between resumes and subsequent pauses. Use the same game-side pan in both directions after the pauses. Check the MP4 and exit Camera with the current screen ID. A subsequent look request on that retired ID must return HTTP 409. Repeat without suspensions on both phones together.
5. Compare each new movie’s SHA-256 after transfer and decode every frame with `python3 scripts/benchmark/clips.py --motion <movie.mp4>`. Check the sequence for a single silent 512 × 512 H.264 track, opening keyframe and strictly increasing timestamps. Run `bash scripts/check.sh` for the [timeout and Back regression tests](../vodka/asi/src/exit.rs).

The [numeric results](camera-render-gap.csv) distinguish an explicit Stop from an automatic finish. Durations come from the MP4. Source span and wall time come from the Android recorder. A movement pair is a consecutive pair of 32 × 32 thumbnails whose mean grayscale change exceeds three levels. Screen IDs are local to each game session. A process suspension also stops network work, so these tests cannot isolate Wi-Fi latency or estimate the natural incidence of rendering stalls.
