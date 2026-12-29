# Camera Pro bandwidth option · build 57

**Keep the default for responsiveness.** This option reduces the amount of data in some live camera pictures. The Wi-Fi tests still showed long pauses. If you care most about the saved movie, start with [Also save a copy from the PC](camera-pro.md#save-a-second-video-from-the-pc).

## Try it

1. Use build 57 of the Android app and its matching native PC relay. Pair securely. Older apps and relays continue using ordinary JPEGs.
2. Set `IFRUIT_CAMERA_PACK=1` in the launch environment of the game that starts the relay, or on the separate native relay. Restart that process.
3. Open Camera in the game. This setting applies to compatible Android viewers individually. It leaves the PC copy, browser, Python relay and Android tile stream unchanged.
4. To turn it off, remove the setting and restart the relay. No change of pairing or recording settings is needed.

For a diagnostic run, set `IFRUIT_CAMERA_TRACE=1` too. After disconnect, look for `camera pack=zeros-v1` in the relay log. The counts cover multipart pictures selected for that subscription, including time outside the recording. The byte savings include the change in part headers. A selected picture can still be lost on disconnect.

## How the phone gets the same picture

The lower control area of many game camera JPEGs has long stretches of zero bytes. The paired Android client offers `X-iFruit-Camera-Pack: zeros-v1` on a dedicated pinned stream. The native relay confirms it on the response. It strips the preference before contacting the game. Only timed camera images in a stream of unknown total length are eligible. The PC recording and pacing policy both see the full original first.

For each selected picture, the relay can replace up to 16 runs of at least 64 zeros. It only does this if it can save at least 256 bytes. Otherwise the same connection carries a normal JPEG. A compact part uses `application/x-ifruit-zeros-v1`. The body starts with the original size as an unsigned big-endian 32-bit integer and a one-byte run count. Each run has two more big-endian 32-bit counts for literal and zero bytes, followed by the literal bytes. The remaining bytes after the last run are literal. The part length counts the wire body.

Android checks both lengths, restores the zeros into the normal input buffer and checks the timed route and end marker before passing the picture to the recording queue and decoder. Truncated or invalid runs fail the stream. No compression state crosses a frame boundary.

## Byte-for-byte comparison

We passed archived native JPEGs through the Go packer and Java stream reader. All 8,120 reconstructed pictures matched the original bytes, including the route and timestamp. Each benchmark part included the native boundary, headers and trailing line break.

| Source | Pictures | Original bytes | Packed bytes | Saved |
| --- | ---: | ---: | ---: | ---: |
| PengVIn | 2,362 | 54,482,273 | 49,746,075 | 8.69% |
| Stock Vodka | 5,758 | 80,066,267 | 69,114,960 | 13.68% |

These percentages describe this archive. The amount of repetition varies with the scene and encoder.

## Moving Wi-Fi replay

We replayed the same 300 Vodka camera JPEGs at 44 Hz. Each phone recorded four 22-second windows through separate connections, alone with a local desktop observer. REDMAGIC ran packed, ordinary, ordinary, packed. Fold7 used the reverse order. The Android test preview logged decoder handoffs. Relay diagnostics reported 2,684 packed pictures and 5,375,498 bytes saved across the four enabled subscriptions.

| Phone | Delivery | TCP Mbit/s | Mean p95 age | Time over 250 ms old | Saved fps | Movie gaps over 250 ms | Worst gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Ordinary | 3.91 | 427 ms | 15.30% | 19.20 | 6 | 455 ms |
| Fold7 | Packed | 3.49 | 457 ms | 19.13% | 18.58 | 9 | 636 ms |
| REDMAGIC 9 Pro | Ordinary | 3.65 | 534 ms | 28.41% | 17.97 | 12 | 545 ms |
| REDMAGIC 9 Pro | Packed | 3.39 | 527 ms | 28.57% | 18.42 | 10 | 750 ms |

TCP data rate includes retransmissions. Age follows the last picture handed off by the Android decoder, sampled every 10 ms from its scheduled desktop publication. It excludes display scanout. The fastest uptime probes took 26–44 ms and the offset estimates differed by up to 6.3 ms. Small age changes are inconclusive. The relay binary in this replay still forwarded the offer to the local fixture, which ignored it. The packaged relay removes that header upstream.

[Replay results](camera-pack.csv) · [Relative timings](camera-pack.json.gz)

## Live games over router Wi-Fi

On December 29, 2026 we used an isolated Linux PengVIn profile and stock Vodka with VISE under Proton Experimental. Both used the same copied story save, with frame generation off. Vodka used a single VKD3D queue. We confirmed the packaged plugin loaded in each game. The first PengVIn dry run identified a mismatched graphics runtime. We paired the private runner with its matching runtime. Camera showed **Unavailable** in the truck. We moved the character on foot before recording in each game.

The desktop and both phones used router Wi-Fi with no ADB forwarding or reverse tunnels. Fold7 used the cover screen and wireless debugging. REDMAGIC used USB debugging. The private Android preview counted restored bytes in the recording queue. It withheld the packing offer for the ordinary runs. The game and PC relay were unchanged within each comparison. We paused the local language model during play. An independent desktop viewer recorded JPEG sizes and publication times in RAM.

Each phone supplied the same previously recorded movements to both games through desktop controls, with six alternating passes. We checked the red recording indicator at both ends. The game rendered fresh pictures. This measures recording delivery during a pan. It excludes a fresh sensor gesture, touch response, physical display timing and handset energy.

Each game ran four takes with one phone connected at a time. PengVIn ran Fold7 packed, REDMAGIC ordinary, Fold7 ordinary and REDMAGIC packed. Vodka ran REDMAGIC packed, Fold7 ordinary, REDMAGIC ordinary and Fold7 packed. We interrupted every PC copy halfway through a JPEG, then checked its retry against the desktop observer and both saved tracks using the [recording clock checks](camera-resume-live.md).

| Game | Phone | Delivery | Body bytes saved | Original fps | Gaps over 250 ms | Longest gap | Time beyond 250 ms | Longest PC copy gap |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | Ordinary | 0% | 19.17 | 2 | 409 ms | 0.41% | 126 ms |
| PengVIn | Fold7 | Packed | 3.76% | 15.63 | 8 | 523 ms | 1.56% | 157 ms |
| PengVIn | REDMAGIC | Ordinary | 0% | 16.72 | 9 | 609 ms | 3.24% | 84 ms |
| PengVIn | REDMAGIC | Packed | 9.36% | 23.75 | 0 | 98 ms | 0% | 98 ms |
| Vodka | Fold7 | Ordinary | 0% | 12.73 | 6 | 351 ms | 1.03% | 92 ms |
| Vodka | Fold7 | Packed | 6.29% | 16.67 | 8 | 425 ms | 2.03% | 76 ms |
| Vodka | REDMAGIC | Ordinary | 0% | 14.14 | 14 | 436 ms | 3.27% | 74 ms |
| Vodka | REDMAGIC | Packed | 1.37% | 11.47 | 10 | 516 ms | 3.44% | 88 ms |

Body savings use the original size of each picture received in that take, including uncompressed pictures. They include the size of the replacement body but exclude the MIME headers, TLS, TCP and PC copy. The first still is separate. A 400 ms interval contributes 150 ms to time beyond 250 ms.

Packing removed bytes in every enabled take. Only the PengVIn REDMAGIC comparison improved both the longest gap and time beyond 250 ms. On Vodka REDMAGIC the pause count fell while the longest gap and time beyond 250 ms rose. Each condition ran once. Scene detail, game cadence and network conditions changed. For example, Fold7 received PengVIn pictures averaging 32.9 kB before packing in the enabled take and 24.2 kB in the control. These results cannot establish a latency improvement.

### Why a smooth movie can still hide a live pause

Across 323.9 seconds of original recordings, Android logged **165 intervals longer than 250 ms** between complete pictures entering the recording queue. In 159 cases the two game publication timestamps were at most 100 ms apart. In 89 cases at least 250 ms of game pictures arrived within the next 100 ms, measured from the first picture after the pause. These counts can overlap. The calculation uses differences within each clock and requires no offset estimate.

The longest read took 692 ms. The longest interval between finishing a read and beginning the next was 10.5 ms. No recording queue overflow was reported. The pattern is consistent with delayed delivery followed by bursts. Each read includes socket waits, TLS, parsing, reconstruction and thread scheduling. The measurements cannot isolate the radio or establish when the display changed.

All 5,267 frames in the eight originals and 6,573 frames in the eight PC copies decoded. The saved originals contained 57 intervals over 250 ms. The copies contained none. All eight retry positions, clip hashes, opening indicators, closing indicators and track clocks passed. The desktop observer matched 5,476 of 5,485 received pictures by publication time. The nine unmatched pictures are included in the handset counters.

[Live measurements](camera-pack-live.csv) · [Relative timelines](camera-pack-live.json.gz) · [Reproduction steps](../scripts/benchmark/README.md#camera-pro-lossless-wi-fi-packing)

## Qualification and limitations

The phone trials used separate instrumented previews. The first Wi-Fi replay preview inherited the project signing key from its build environment. We removed the preview and its signed APK. The live game preview used a separate test key. Both benchmark builders now force a key inside their new private folder. We rebuilt each with a deliberately set external path, verified that path stayed unused and checked that neither signing certificate matched the bundled app.

We verified all transferred movie hashes against the phones and decoded all 16 game files again from the archived measurements. The original iFruit package paths and movie lists matched their starting inventories after cleanup on both phones. The 108 save entries across the two installed game paths and three installed plugin files kept their checksums. The game tests used disposable profiles.

All nine final local package checksums matched on a repeat build. We also checked package upgrades from build 56 to 57 and rollback on Linux with PengVIn, stock Vodka and Bogdy inputs. Bogdy was an installer check only in this study. Native Windows is unverified.

On an Android 16 emulator, the bundled signed APK received a mixture of JPEGs with and without added zero runs. The first run closed the relay before its stream report was available. The test now closes the viewer and waits for the report. On repeat the relay logged 437 packed pictures and 880,992 bytes saved across the subscription. Both 36-frame movies decoded and played, and a subsequent camera exit saved a 21-frame original. The signed 56 to 57 upgrade kept the previous movie bytes, pairing, playback and recording details. Emulator playback checks logged decoder warnings including “no frame”. A brief visual glitch between sampled checks remains possible. Only the disposable emulator used loopback redirection.

[Repeat the tests](../scripts/benchmark/README.md#camera-pro-lossless-wi-fi-packing) with the matching [build 57 APK](../pengvin/ifruit-companion/native/assets/iFruitCompanion.apk).
