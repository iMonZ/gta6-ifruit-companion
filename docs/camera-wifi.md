# Camera Pro over router Wi-Fi with recorded motion

For the later test with updated PengVIn controls, see [Camera Pro pan timing](camera-pan.md).

Both phones controlled both running games and saved playable video. **The largest problem was missing pictures on the way to the recorder.** The eight MP4s had 21 intervals longer than 250 ms. One was the transition from the initial preview picture to the first queued frame. During the other 20, a local observer saw 377 intermediate pictures. On the slowest interval, the game supplied 30 pictures between two frames that appear 709 ms apart in the phone video.

For a shot you want to keep, enable [the optional PC copy](camera-pro.md#save-a-second-video-from-the-pc) before you start. It saves a second version from the desktop stream. This experiment measured the default phone recording with that option off. It did not verify recovery of these particular pauses.

## What the phones saved

Each row covers two recordings of about 22 seconds. Both phones used their own recorded movements, then fixed horizontal pans. The earlier [local controller test](camera-response.md) bypassed the phone and Wi-Fi. Here the recorded rotation replaced the live rotation sensor in a test build. The Android input queue, network, running game, camera stream, recorder and saved files were all real.

| Game | Phone | Decoded frames | Gaps over 250 ms | Longest gap | Intermediate pictures during longest gap |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 1,055 | 1 | 344 ms | 9 |
| PengVIn | REDMAGIC | 1,062 | 3 | 437 ms | 11 |
| Vodka | Fold7 | 828 | 9 | 659 ms | 27 |
| Vodka | REDMAGIC | 809 | 8 | 709 ms | 30 |

- The local observer’s largest publication interval inside any of the 20 matched pauses was 54.58 ms on PengVIn and 42.05 ms on Vodka. The 263 ms preview interval on PengVIn REDMAGIC has no earlier queue timestamp. The [pause list](camera-wifi-gaps.csv) leaves that comparison empty.
- The live relay reported 18 writes of at least 80 ms across the two PengVIn phone sessions and 65 across the Vodka phone sessions. Their maxima were 766 and 697 ms. Local observer writes peaked at 0.33 and 1.06 ms. These counters cover whole connections, including time between clips. The relay also intentionally skipped pictures after blocked writes. The counts cannot assign an individual pause to the relay, either Wi-Fi radio, TCP buffering or the handset.
- All eight queue overflow counts were zero. In 10 matched pauses the two pictures on either side entered the handset queue less than 20 ms apart. A burst can arrive close together while leaving a long gap on the recorded timeline. The [delivery table](camera-wifi-delivery.csv) includes read stalls and the 95th percentile of queue arrival time minus source time, relative to the lowest such difference in that clip. This removes the constant clock offset. It measures excess delay above the fastest delivery observed in the recording.

## Response to a turn

The times below start at the replay callback on Android. They end when the first picture with at least 0.2 pixels of horizontal movement in the new direction enters the recording queue. We tracked the decoded movement and used that picture’s original queue timestamp. Each median combines four trials, two speeds and two starting directions. The same handset monotonic clock covers both events. This includes delivery back to the phone and excludes physical display scanout, playback, encoder completion and human reaction time.

| Game | Phone | Start, median | Reversal, median | Saved speed at 150 counts/s | Saved speed at 300 counts/s |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 134 ms | 164 ms | 11.86 px/s | 23.53 px/s |
| PengVIn | REDMAGIC | 321 ms | 145 ms | 11.57 px/s | 25.85 px/s |
| Vodka | Fold7 | 387 ms | 353 ms | 14.50 px/s | 38.61 px/s |
| Vodka | REDMAGIC | 325 ms | 178 ms | 15.56 px/s | 39.88 px/s |

The [32 response samples](camera-wifi-pans.csv) range from 93 to 668 ms. Speed is the median signed horizontal displacement divided by the sampled time span in each direction. One PengVIn REDMAGIC 300 counts/s window failed tracking after its first response, leaving three valid speed trials in that cell.

**The close agreement in local testing did not carry through to the phone tests.** At 300 counts/s, rescoring the earlier local runs with the same lower tracking region gave 39.61 px/s on PengVIn and 40.68 px/s on Vodka. In the new runs, tracking all desktop pictures before phone delivery gave 23.96 and 29.14 px/s on PengVIn for Fold7 and REDMAGIC, versus 34.99 and 36.33 on Vodka. The difference is already present upstream of MP4 encoding. The input path, timing, observer load, framing and views differed between runs. This does not isolate a single cause or justify a fixed sensitivity adjustment.

## Does starting midway through a hold change the result?

We scored two recorded holds totaling 3.95 s, first with no prior commands, then with 800 ms of the original movement leading into each hold. We reversed that order in the second recording. Both conditions used the same prefiltered Android deltas in the scored window. The lead-in changes the history available to the desktop controller and network. It also changes the framing.

Each cell is mean total travel in pixels across the two holds, averaged over the two recordings. Smaller numbers indicate less tracked movement. A pause can hide movement, so compare the [full desktop timeline](camera-wifi-source.csv) with the [selected pictures and video](camera-wifi-motion.csv). The selected column uses the exact source JPEGs that went into the phone encoder. The paired values show **from rest → with lead-in**.

| Game | Phone | All desktop pictures | Selected desktop pictures | Saved MP4 |
| --- | --- | ---: | ---: | ---: |
| PengVIn | Fold7 | 14.07 → 16.44 | 13.91 → 16.28 | 12.60 → 14.79 |
| PengVIn | REDMAGIC | 38.46 → 35.29 | 38.52 → 35.75 | 35.85 → 33.89 |
| Vodka | Fold7 | 3.38 → 2.93 | 2.57 → 1.96 | 2.09 → 1.71 |
| Vodka | REDMAGIC | 5.70 → 6.01 | 5.16 → 5.40 | 4.85 → 5.07 |

On Vodka, adding the lead-in reduced measured Fold7 movement at the primary 100 ms scoring offset. At 200 ms, the two saved results were 1.95 and 1.96 px. The earlier concern about small unintentional movements remains open. The evidence comes from one person, two traces and two repetitions per runner. This is too little to retune stabilization by phone.

## Test conditions and limits

- The two physical phones ran an instrumented build 51 preview under a separate package name. The preview used the [build 51 filter output](camera-motion-51.md) calculated over each complete trace. We replaced the rotation listener with timed replay at the input to the normal 2× gain and 16 ms batching path. The preview logged callback, WebSocket dispatch and admitted picture timestamps and stopped recording automatically. A dispatch is not an acknowledgement from the game. The exercise did not retest live sensor handling, shutter hardware or the unmodified release APK.
- Both phones used the router and the desktop used Wi-Fi. We checked each handset route, the desktop route and active peer on the pinned Android HTTPS listener and verified empty ADB forward and reverse lists. Fold7 used wireless debugging, REDMAGIC USB. Only one test phone was active at a time. We ran Fold7 A then B and REDMAGIC B then A on PengVIn. Vodka ran REDMAGIC A then B and Fold7 B then A. The local model service was paused and later restored. A low-priority single-thread picture analysis started during the last few seconds of PengVIn REDMAGIC A.
- The games used isolated profiles with the same copied starting save, frame generation off and the [previous executable hashes](camera-motion-51.md#verification-and-limits). The player exited the truck and opened Camera on foot. The Fold7 preview went into standby when the game phone was stowed on PengVIn. We woke it before recording. The packaged PengVIn plugin SHA-256 was `6efe327d5c2c07601afc0193187a3fbbd65bc4d8ba0328bab730092279c6a5f0`. Vodka used the [updated ASI](camera-response.md#reproduce-the-measurement) with VISE 0.9.8 under Proton. The instrumented APK SHA-256 was `ac7893f318b31d7a4f7d3a8b0198b7d42a2d0b71a6104d41fca6ac181d82e43d`.
- Each of the eight files matched its handset SHA-256. All 3,754 frames decoded as silent square H.264 video. Each clip opens with a preview frame. The 3,746 remaining frames matched the observer route and publication timestamp and the queue PTS within 100 µs. As a visual check, the largest mean absolute pixel difference between the matched 64 × 64 grayscale thumbnails was 1.32 on a 0–255 scale. The test media and preview were removed from the phones after verification. The original companion package paths, movie file lists, game binaries in the lab and save hashes were checked after cleanup.
- The initial tracker included passing traffic and rejected 13 steps on PengVIn REDMAGIC. We rescored both runners using features from row 336 through 487, retaining the focus-bracket mask and existing consistency thresholds. One step across the 437 ms pause still lacked consistent motion. The affected pan has blank displacements and zero tracks. It remains in the gap data. Tracking all desktop pictures independently covered 3,867 pictures in 64 windows with no gap above 74 ms.

See the [benchmark procedure](../scripts/benchmark/README.md#match-camera-pro-recordings-to-desktop-pictures) for the exact schedule and scoring rules. Source pictures, phone recordings, rotation traces and pairing data stay private.
