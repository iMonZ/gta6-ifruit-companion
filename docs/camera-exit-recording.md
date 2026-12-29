# Exiting Camera during a recording

**All eight controlled takes saved a playable clip and returned a portrait after one Exit.** Both phones recorded motion on both runners. Vodka had long pauses in every clip, particularly on REDMAGIC. The [follow-up with early pacing](camera-guard.md) tested an optional relay change on both phones. If you want to keep a shot, use **Stop**, let saving finish and review **Last clip**. The [optional PC copy](camera-pro.md#save-a-second-video-from-the-pc) gives you another version to check.

## What happened after Exit

Times are milliseconds from the Android Exit touch event, including dispatch. Status is when the app handled the game leaving Camera. Decode refers to the picture the app drew. Commit is Android's hardware frame callback for that portrait. Physical display latency remains unmeasured.

| Game | Phone | Take | Status | Decode | Commit | Video seconds | Frames | Gaps over 250 ms | Longest gap in ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | REDMAGIC | 1 | 213 | 232 | 250 | 8.85 | 221 | 0 | 76 |
| PengVIn | REDMAGIC | 2 | 252 | 273 | 285 | 8.97 | 210 | 0 | 104 |
| PengVIn | Fold7 | 1 | 257 | 289 | 292 | 9.25 | 223 | 0 | 81 |
| PengVIn | Fold7 | 2 | 220 | 262 | 269 | 9.72 | 223 | 0 | 86 |
| Vodka | Fold7 | 1 | 202 | 244 | 248 | 12.45 | 233 | 1 | 275 |
| Vodka | Fold7 | 2 | 188 | 246 | 254 | 11.40 | 213 | 2 | 295 |
| Vodka | REDMAGIC | 1 | 252 | 561 | 574 | 8.99 | 127 | 4 | 400 |
| Vodka | REDMAGIC | 2 | 564 | 580 | 596 | 9.18 | 125 | 6 | 421 |

On Vodka, the in-game phone had already stowed by the final check 950 ms after the tap command returned. All four traces show the intervening portrait committed first. On PengVIn the portrait was still active. The game Back counter advanced once per trial. The [earlier double-Exit comparison](camera-exit.md) tested repeated commands separately.

**REDMAGIC had two different delays on Vodka.** In take 1, another 309 ms elapsed between status and decode. In take 2, status arrived 312 ms later than in take 1 and decode followed in 16 ms. Decode to commit took 13 and 16 ms. Measuring only Android drawing would miss both delays. Status includes the round trip through the game and scheduling on the handset.

## Where the recording paused

All 13 gaps over 250 ms in the controlled takes occurred within the Vodka videos. None was the interval to the final picture. Across the same four Camera sessions the independent desktop viewer saw at most 42.6 ms between game publication timestamps and 42.7 ms between arrivals. The handset's longest JPEG reads were 366 and 510 ms on Fold7 and 521 and 461 ms on REDMAGIC. The longest pause between finishing one read and starting another was under 2.2 ms. The four recorder queues reported zero overflows.

The desktop kept receiving pictures while the phone recordings skipped intervals. These observations leave per-viewer scheduling, network delivery and handset read delays to investigate. They cannot identify a Wi-Fi fault or match each skip to a particular read. The desktop window includes the time in Camera before Record. For example, the two PengVIn REDMAGIC sessions include desktop gaps of 666 and 453 ms, while both MP4s stay below 105 ms. See [earlier frame matching](camera-wifi.md) for a separate experiment with per-frame probes.

### Extra Fold7 take

On the first PengVIn attempt the Fold7 prefixed a screen capture with a 347-byte multiple-display warning. The test reader stopped before the planned pan. Recording continued until we sent Exit separately. The resulting 43.43 s video decoded all 1,041 frames. It had one 360 ms gap starting at 13.49 s. The desktop publication gap stayed below 74 ms. The longest JPEG read reached 291 ms, handoff reached 1.1 ms and the recorder reported zero overflows. The portrait committed in 237 ms. We excluded this take because it lacked the controlled pan and Back counter comparison.

The test reader now accepts the known warning before the PNG. We checked the fix against fresh captures from both previews, including plain output on REDMAGIC. This checks the image format. It does not select a particular foldable display.

## Scope and repeatability

On December 29, 2026 we used separate Linux profiles at 1920 × 1080 on an RX 7900 XTX. PengVIn reported 0.3.3, local build 921253f5 with changes. Stock Vodka ran under Proton Experimental with VISE 0.9.8. We loaded the packaged plugins from the local v1.0.0 build at `770be67` and checked the staged binaries and runtime mappings. SHA-256 prefixes were `8715bfc339f9393a` for PengVIn and `cc608e95e74c78b9` for Vodka. The Android control probe used a separate build 51 preview package, digest prefix `0953ea2e2a0b7d80`. The release APK still needs a separate check.

Each game loaded a copy of the same save. The character stood beside the parked truck. One handset at a time connected over router Wi-Fi to the game-managed relay. A second local viewer logged frame metadata to RAM. ADB used wireless debugging on Fold7 and USB on REDMAGIC, with no forwards or reverse tunnels. Wireless debugging and screen captures add traffic. The optional PC copy was off.

We injected taps on the handset and replayed six seconds of that handset's earlier filtered motion through the desktop look API. The game produced fresh footage. The pan bypassed live sensors and handset input transport. Recording started before the first indicator check, so different capture times produced different video lengths. These two repetitions per pairing test single Exit during recording. They do not measure physical control feel, establish a typical latency distribution or qualify repeated Exit during recording.

Each phone export matched its pulled file by SHA-256. FFmpeg decoded every frame of a single silent 512 × 512 H.264 track with increasing timestamps. Each controlled take had 28–61 changed thumbnail pairs. First, middle and last frames showed the game viewfinder in all nine clips. We removed the temporary previews and their verified exports, compared the original package paths and movie lists, verified all 108 save hashes and restored the paused local model.

The [numeric traces](camera-exit-recording.json) retain relative times and file digests. See the [replay checks](../scripts/benchmark/README.md#exit-during-a-recording) for the procedure. Recordings and sensor data stay private.
