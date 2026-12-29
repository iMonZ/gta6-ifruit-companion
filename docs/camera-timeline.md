# Where Camera Pro recordings paused

**In the first ten recordings, 109 of 111 long frame intervals also appeared in the desktop feed.** They all came from one PengVIn session with the Fold7. The remaining two came from Vodka on REDMAGIC while desktop pictures were still arriving regularly. Faster encoding alone would leave both problems unresolved.

[Recording guide](camera-pro.md#check-a-recording) · [Relative measurements](camera-timeline.json.gz) · [Procedure and verifier](../scripts/benchmark/README.md#long-recordings-and-frame-delivery)

## Saved footage

On December 29, 2026 the two phones saved ten silent 512 × 512 H.264 videos, totaling 509.8 seconds. All 10,430 frames decoded. The recorder queue never overflowed. For each pair of takes the first motion replay was 60 seconds and the repeat was 36 seconds. The app recorded a few more seconds during the surrounding checks. A gap is the difference between adjacent MP4 presentation timestamps, strictly over 250 ms.

| Game and phone | Take | Seconds | Frames | Changed pairs | Gaps | Longest interval (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn · REDMAGIC | 1 | 62.94 | 1,254 | 269 | 0 | 111.77 |
| PengVIn · REDMAGIC | 2 | 39.00 | 757 | 198 | 0 | 103.38 |
| PengVIn · Fold7 | 1 | 62.99 | 1,363 | 5 | 6 | 428.27 |
| PengVIn · Fold7 | 2 | 38.83 | 628 | 0 | 29 | 452.67 |
| PengVIn · Fold7 | 3 | 63.67 | 949 | 21 | 46 | 556.18 |
| PengVIn · Fold7 | 4 | 39.21 | 625 | 21 | 28 | 536.09 |
| Vodka · REDMAGIC | 1 | 62.76 | 1,324 | 197 | 2 | 297.71 |
| Vodka · REDMAGIC | 2 | 38.66 | 965 | 121 | 0 | 67.99 |
| Vodka · Fold7 | 1 | 62.86 | 1,595 | 135 | 0 | 82.38 |
| Vodka · Fold7 | 2 | 38.85 | 970 | 84 | 0 | 113.04 |

The motion check counts adjacent 32 × 32 grayscale thumbnails that differ by more than three levels on average. **PengVIn Fold7 take 2 failed that check.** The view panned across a dark truck door. We kept the timing evidence and repeated both lengths from farther away. Both wider views passed. Excluding the failed motion trial leaves 80 desktop gaps among 82 long recording intervals. The scenes, phone pacing settings and host conditions differed, so the table cannot rank the phones or runners.

## PengVIn and memory pressure

The [readback experiment](camera-readback.md) repeats the pan while switching between a fresh GPU allocation and a completed buffer on the same runner.

The local observer matched every picture received by Android. The relay trace covered every PengVIn recording. In 104 of the 109 gaps neither the observer nor the relay saw another publication between the two recorded pictures. In five, the phone received one intermediate picture that it skipped when sampling. Even in those five there was a publication interval above 250 ms. In the longest case, the 556 ms recording gap included a 536 ms desktop gap.

During the wider views we sampled Linux memory pressure for the game process group about every 100 ms. For each consecutive desktop publication in the recording window we used the last sample at or before the first local arrival and the first sample at or after the next. The percentage is the increase in the group's memory PSI **full** counter divided by elapsed time in that window. The counter measures time that all runnable work in the group was stalled on memory.

| Fold7 take | Long publication intervals | Median time stalled | Other intervals | Median time stalled |
| --- | ---: | ---: | ---: | ---: |
| 3 | 46 | 37.06% | 942 | 0.21% |
| 4 | 28 | 39.78% | 622 | 0.16% |

The samples overlap. They establish a timing association and cannot isolate an allocator, the GPU, the game thread or a particular background process. The local model service was paused during the runs, but swap was nearly full during spot checks. A useful next comparison would hold the scene and phone fixed while varying host memory pressure and collecting render and capture timings. These runs do not justify a Wi-Fi change for the PengVIn gaps.

## Vodka and delivery

The [socket timing follow-up](camera-writes.md) adds individual write times and compares HTTP framing on both phones. The older measurements below only have aggregate write counts.

In REDMAGIC take 1 the local observer saw no interval above 25 ms within either gap. The two recorded pictures bracketing each gap completed their reads just 9.1 ms and 20.9 ms apart. The phone preserved the desktop timing in the saved video. Counting only slow reads would miss these gaps.

- At 13.36 s, the recording held for 297.71 ms. The observer saw 13 intervening pictures. The relay had already overwritten the corresponding decisions. The exact reason they failed to arrive remains unknown.
- At 47.82 s, the recording held for 250.76 ms. The relay replaced eight pending pictures with newer ones and skipped two for pacing. Android received one additional picture 22 ms after the previous publication and skipped it during sampling.

The relay counted 25 writes lasting at least 80 ms on this subscription. The maximum was 192 ms. The report does not timestamp individual writes or locate the source of backpressure. Across all ten recordings the desktop observer matched 14,657 of 14,657 phone arrivals and the retained relay reports matched 12,970.

## What ran

We tested the local v1.0.0 packages from `69c9a34` on Linux PengVIn and stock Vodka VISE under Proton, using isolated profiles and the same starting save. We used a separate build 53 Android preview with numerical recording and touch probes. The phones connected one at a time over secure router Wi-Fi. ADB used USB for REDMAGIC and wireless debugging for Fold7, with no port forwarding. Wireless instrumentation adds traffic. The PC copy and shared pacing were off. We confirmed Early pacing on REDMAGIC and Standard on Fold7.

The desktop replayed each handset's recorded movement through the game look API, reversing direction every six seconds. This exercised live game rendering and Wi-Fi delivery to the phone. It bypassed the live gyro and its upstream network path. The games used different vehicle exit bindings. We verified the character was on foot before recording. We reopened the home grid between takes when a game conversation appeared. The Fold7 used a fresh PengVIn session after its lock screen interrupted setup.

Two rapid Exit taps produced one game Back per recording. The first REDMAGIC Vodka log lost the opening Record touch. Its queue clock, recording indicators, both Exit taps, return picture and MP4 were available. The verifier reports no touch-to-touch duration for that take. All ten preview exports were checked against their handset hashes and removed along with the temporary apps. The original package paths, movie lists and 108 original save hashes matched after testing.

## Follow-up build

The previous opt-in relay diagnostic kept only the last 2,048 decisions per stream. All four Vodka subscriptions exceeded that limit. The longest contained 3,516 decisions. The new limit is 4,800 per stream, enough for 80 seconds at 60 publications per second. The last eight completed reports remain available. Normal streams do not allocate this trace. Pacing and frame selection are unchanged.

A 4,500-picture regression lost 2,452 decisions before the change. The new Go race test and two synthetic HTTPS streams through the rebuilt Linux package retained all 4,500. Both local package builds produced the same checksums and kept the signed Android APK unchanged.

### Live verification with the rebuilt Vodka package

We repeated the 60-second motion on both phones in a fresh Vodka session with the rebuilt VISE plugin. We reversed phone order, kept the same preview APK and collected the opening touch events before starting the pan. The observer and relay matched all 4,751 phone arrivals. The relay retained **all 6,278 decisions** across the two camera streams. Both files passed hash, full decode, motion and timing checks. Both rapid Exit sequences produced one Back each.

| Phone | Relay decisions | Evicted | Seconds | Frames | Gaps | Longest interval (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | 3,191 | 0 | 64.05 | 1,391 | 2 | 273.10 |
| REDMAGIC | 3,087 | 0 | 62.86 | 1,593 | 0 | 78.19 |

At 13.04 s on Fold7, the relay replaced three pictures and discarded seven stale pictures. At 54.53 s it replaced seven and skipped four for pacing. Every intervening publication had a recorded decision, including the early gap that would have fallen outside the old history. Repeating the test on the same router produced different results per handset. This validates the diagnostic coverage. It does not establish a performance improvement.

See the [follow-up measurements](camera-timeline-followup.json.gz). The temporary apps and verified exports were removed again. Original package paths, movie lists and save hashes matched. The expanded trace has live coverage on Vodka under Proton. The rebuilt PengVIn plugin, native Windows, other runners and signed handset APK did not undergo this follow-up.
