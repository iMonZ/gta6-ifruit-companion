# Camera Pro pan timing on PengVIn and Vodka

**PengVIn held the picture steadier on both phones. Fast pans moved closer to Vodka, especially on REDMAGIC.** The two games still respond differently. At the medium speed PengVIn went from slower than Vodka to faster. The recordings also had more pauses than in the [previous Wi-Fi test](camera-wifi.md). Enable the [optional PC copy](camera-pro.md#save-a-second-video-from-the-pc) before recording a shot you want to keep.

The [follow-up traffic class test](camera-class.md) replayed the same moving Vodka pictures to both phones and measured how long the viewfinder showed old frames.

## What changed in the recordings

We replayed each handset's recorded movement through that phone over router Wi-Fi into each running game. Each pair of 22-second recordings included two holds totaling 3.95 seconds, repeated with an 800 ms lead-in, then fixed pans in both directions. The table shows **previous → current** measurements of the decoded phone videos. Less travel during a hold means a steadier shot. During a turn the goal is similar response across games at the same input speed.

| Runner and handset | Hold from rest, px | Hold with lead-in, px | Pan at 150 counts/s, px/s | Pan at 300 counts/s, px/s |
| --- | ---: | ---: | ---: | ---: |
| PengVIn Fold7 | 12.60 → 3.58 | 14.79 → 2.88 | 11.86 → 19.72 | 23.53 → 31.50 |
| PengVIn REDMAGIC¹ | 35.85 → 10.67 | 33.89 → 7.26 | 11.57 → 18.02 | 25.85 → 37.67 |
| Vodka Fold7 | 2.09 → 2.40 | 1.71 → 2.24 | 14.50 → 14.92 | 38.61 → 37.74 |
| Vodka REDMAGIC | 4.85 → 7.04 | 5.07 → 5.08 | 15.56 → 15.77 | 39.88 → 38.75 |

¹ One timestamp in PengVIn REDMAGIC A failed the strict match. The table includes a supplemental analysis of that recording. Using **only order B** for both runs still gave 35.96 → 10.15 px from rest and 38.30 → 6.54 px with lead-in. See [frame validation](#frame-validation) for details.

The [full desktop timeline](camera-pan-source.csv) also showed less motion from rest on PengVIn. Fold7 went from 14.07 to 3.79 px and REDMAGIC from 38.46 to 10.50 px. Camera delivery pauses alone cannot explain those reductions. On Vodka, REDMAGIC went from 5.70 to 7.87 px on the desktop despite unchanged stick math. The older and newer runs occurred in separate sessions with different scene content and network conditions. Each phone contributed just one person's trace.

We summed the travel of both holds per condition and averaged the two orders. Speeds are medians across four signed displacements divided by their observed spans. The earlier PengVIn REDMAGIC fast pan and the current Vodka REDMAGIC medium pan each had three usable windows. The latter lost tracking across the longest gap. The [paired measurements](camera-pan-motion.csv) keep missing steps out of movement estimates. A 100 ms window offset was primary. At 0 and 200 ms the same PengVIn hold improvement remained, while the Fold7 fast pan measured 28.25 and 27.51 px/s. Exact speeds depend on where the window cuts through the reversal.

## Where the delays appeared

| Runner and handset | Decoded frames | Gaps over 250 ms | Longest gap | Median start | Median reversal |
| --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn Fold7 | 1,076 | 3 | 399 ms | 128 ms | 153 ms |
| PengVIn REDMAGIC | 1,031 | 3 | 365 ms | 132 ms | 158 ms |
| Vodka Fold7 | 839 | 12 | 624 ms | 302 ms | 223 ms |
| Vodka REDMAGIC | 825 | 10 | 935 ms | 150 ms | 172 ms (3 of 4) |

[Response times](camera-pan-pans.csv) run from the actual Android callback to admission of the first picture moving at least 0.2 px in the requested direction. Each cell normally has four samples. Both timestamps use the handset clock. The measurement includes the trip through the running game and back to the phone. It excludes screen scanout and encoder completion.

One fast Vodka reversal on REDMAGIC did not register within the one-second observation window. The [next matching picture](camera-pan-reversal.csv) arrived at **1,026 ms**. The picture admitted at 935 ms was still moving in the old direction and had accumulated 1,267 ms of extra delay relative to that clip's fastest delivery. This is queue admission time minus publication time, less the smallest such difference in the same clip. It removes a constant clock offset. In this run the 95th percentile was only 251 ms, so that percentile alone missed the worst stall.

The [28 long intervals](camera-pan-gaps.csv) included 49 intermediate desktop pictures on PengVIn and 417 on Vodka. At the longest gap, 41 pictures were available locally. The largest interval between their publications was 31.31 ms. The two pictures bracketing that gap entered the phone queue only 17.46 ms apart. In 17 of 28 gaps the pictures arrived less than 20 ms apart.

All [recorder queue overflow counts](camera-pan-delivery.csv) were zero. Relay writes of at least 80 ms occurred 20 times on PengVIn and 45 times on Vodka. Their maxima were 394 and 959 ms. Local observer writes peaked at 0.92 and 1.94 ms. These connection totals include time between clips. The evidence points to delayed or skipped delivery after publication. It cannot separate relay pacing, TCP buffering, Wi-Fi and handset reads. This experiment used the viewfinder JPEG stream and the phone's local H.264 recorder. It did not compare Android screen mirroring transports.

## What changed

PengVIn still limits how far an isolated swipe can move the viewfinder. A stream of deltas spanning at least 6 ms now controls the camera using velocity. This lets successive game ticks sample the same turn between phone updates. An explicit zero command clears motion immediately. A continuous turn expires 45 ms after the last accepted group. The game also checks camera state and viewer presence.

Both runners use [the same timing code](../pengvin/ifruit-companion/src/camera_motion.rs). It groups closely spaced deltas, smooths velocity over 35 ms and uses roughly 160 ms of direction history to decide how much to compensate for the game's dead zone. A strong reversal clears the direction history. Each runner still applies the result differently.

- Vodka mixes the result into the gamepad report. In a deterministic comparison with the previous implementation, both axes matched bit for bit on 600,000 samples from 100,000 input events, including samples at the expiry boundary.
- PengVIn applies a native control on the game thread. Using Vodka's response directly made a 25 counts/s turn move at 27.14 px/s. A second trial with less compensation slowed the 150 counts/s pan to 13.84 px/s. The [selected curve](../pengvin/ifruit-companion/src/camera.rs) increases gain more slowly above 150 counts/s.

## Local game calibration

Median horizontal travel in pixels per second, with four one-second pans at each speed, split equally between directions. The two reference columns use earlier [PengVIn](camera-motion-51.md) and [Vodka](camera-response.md) trials. These are picture measurements on the 512-pixel viewfinder. Framing, game timing and scene content affect them.

| Input, counts/s | Earlier PengVIn | Vodka reference | Updated PengVIn |
| ---: | ---: | ---: | ---: |
| 25 | 7.02 | 7.00 | 5.29 |
| 50 | 9.87 | 9.11 | 7.84 |
| 75 | 11.43 | 10.84 | 10.02 |
| 100 | 13.45 | 12.76 | 12.31 |
| 125 | 16.95 | 15.48 | 14.89 |
| 150 | 18.63 | 18.51 | 19.65 |
| 200 | 24.99 | 23.79 | 29.77 |
| 300 | 40.27 | 40.28 | 38.82 |

Timing still matters. At 300 counts/s, sending updates evenly at 25, 50 and 100 Hz gave 37.66, 40.74 and 38.35 px/s respectively. Sending two back-to-back every 40 ms gave 31.16 px/s. At 50 counts/s the paired pattern was faster than any of the evenly spaced trials. Each timing pattern had just one pan per direction.

The [local measurements](camera-pan-local.csv) include all three candidates in order. The curve and low-speed trials use 50 Hz. In the burst trials, rate labels give counts/s, update frequency (0 for pairs) and direction. The holds identify the phone, hold index, Android filtering build and repetition. Local scoring starts 50 ms after input and uses the standard tracking region.

With the build 51 deltas replayed locally, the two recorded holds averaged 3.17 px of combined travel on Fold7 and 7.27 px on REDMAGIC over four repetitions. The previous PengVIn measurements were 22.60 and 45.31 px. The new controller also changed the ranking of the two Android filters. In the same launch, the older build 49 deltas produced even less motion (2.49 and 5.92 px). That comparison covers only two holds per handset. We kept the Android filter unchanged.

## Frame validation

The eight silent 512 × 512 H.264 files matched the phone hashes and all 3,771 pictures decoded. Each recording begins with an untimed preview. Of 3,763 queued pictures, **3,762 met the 100 µs timestamp tolerance**. The release benchmark tool still rejects PengVIn REDMAGIC A. Its 347th queued picture was due at 15,304,024 µs and stored at 15,303,922 µs, a 102 µs difference.

For that clip only, a separate diagnostic run used a 250 µs limit. The smallest spacing in that file was 27,456 µs. All 518 queued pictures had unique source matches on route and publication timestamp, with strictly increasing times. As a visual cross-check, we compared each decoded picture with the corresponding top square of the source JPEG after reducing both to 64 × 64 grayscale. Across all eight files the largest mean absolute difference was 1.24 on a 0–255 scale. The [validation table](camera-pan-match.csv) reports strict failures per clip. This check does not turn the exceptional file into a strict pass.

We tracked features from row 336 through 487 to reduce the influence of passing traffic, with the existing focus mask. The separate full desktop analysis covered 3,938 pictures in 64 windows. Its largest delivery gap was 66.92 ms. The [benchmark procedure](../scripts/benchmark/README.md#reproduce-the-published-motion-comparison) includes the schedule and commands for comparing the published tables. Raw traces, desktop pictures and phone media stay private.

## Test environment

- The instrumented Android build 51 preview used the same APK and [recorded inputs](camera-wifi.md#test-conditions-and-limits) as before. It replaces live sensor readings with the filtered movements ahead of the normal gain and batching path. We did not repeat the live physical sensor or volume-button tests. Neither handset camera was used.
- Fold7 used wireless debugging and REDMAGIC 9 Pro used USB. Both handsets and the PC used router Wi-Fi for game traffic. We checked the active HTTPS peer, desktop and handset routes, and empty ADB forward and reverse lists. One phone was active at a time. PengVIn ran Fold7 A/B then REDMAGIC B/A. Vodka ran REDMAGIC A/B then Fold7 B/A. The optional PC recording was off.
- We used the [same game executables](camera-motion-51.md#verification-and-limits) in separate test profiles with copied saves. The player exited the truck and opened the camera on foot. PengVIn's packaged plugin SHA-256 was `6261d78e629296dec4324e561daacab6b8450e0b39a9ca5155427fed4c00e66e`. Vodka ran under Proton with VISE 0.9.8 and packaged ASI `05c8df6ce38dd25f46b8542532534689b09eb62b687114bfd82061ced15043e4`. The standalone source kit passed a Windows target compile check against `1066fa2b18151d5fef750e64839d47a477320fbc`. We did not play that build or test native Windows.
- The local model service was paused during gameplay and passed its health check after restoration. We removed the verified test movies and the separate preview app on both phones. Original companion package paths, movie lists, test binaries, relays and save hashes matched the preflight checks.
