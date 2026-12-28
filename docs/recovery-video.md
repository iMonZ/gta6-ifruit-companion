# Dependency-aware H.264 recovery on Wi-Fi

**The new receiver recovered sooner when the game fell behind.** Across 12 publisher pauses per version, median time from resume to the first game-accepted picture fell from **53.5 ms to 5 ms**. The previous receiver requested 15 refreshes across 12 pauses. The new receiver requested none. Ordinary playback showed mixed latency changes.

## Recovery under controlled backpressure

Each cell lists the three times in milliseconds after the publisher resumed. The intentional 93–94 ms sleep is excluded. Counts are totals over the three pauses. Each arrow runs from the previous to the new receiver.

| Game | Phone | Previous | New | Complete pictures skipped | Refresh replies |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 18 / 74 / 87 | 4 / 5 / 5 | 4 → 0 | 4 → 0 |
| PengVIn | REDMAGIC | 56 / 56 / 78 | 3 / 7 / 4 | 4 → 0 | 4 → 0 |
| Vodka | Fold7 | 45 / 44 / 47 | 6 / 2 / 4 | 4 → 1 | 3 → 0 |
| Vodka | REDMAGIC | 62 / 51 / 40 | 7 / 5 / 6 | 3 → 0 | 4 → 0 |

At least two pictures finished assembly while paused in 12 previous and 10 new cases. Restricting the comparison to these cases gives the same medians. The one skipped picture on the new path was superseded by an IDR. On Vodka with Fold7, the relay delivered picture 1589 and then accepted 1591 across a gap without requesting a refresh. This tests the failure mode in the [earlier 507 ms observation](adaptive-video.md#the-507-ms-fold7-observation). It does not establish the same benefit for a lost fragment or a radio outage.

## Ordinary moving video

All eight Auto sessions used encrypted UDP throughout the timed interval. No decoder refreshes or published sequence gaps occurred during ordinary playback with either implementation. None of the matched observations exceeded 250 ms. There was one window per combination. Differences in ordinary latency cannot be attributed to recovery from a broken chain in these windows.

| Game | Phone | Frame age p50 / p95 (ms) | Encoder output to visible p50 / p95 (ms) | Desktop p50 (ms) | Mbit/s |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 129 / 163 → 150 / 183 | 51 / 70 → 55 / 73 | 14.7 → 15.3 | 2.19 → 2.22 |
| PengVIn | REDMAGIC | 145 / 181 → 157 / 193 | 56 / 76 → 58 / 75 | 14.9 → 15.3 | 2.27 → 2.25 |
| Vodka | Fold7 | 156 / 191 → 136 / 171 | 77 / 97 → 73 / 91 | 23.5 → 23.7 | 2.18 → 2.19 |
| Vodka | REDMAGIC | 171 / 210 → 176 / 214 | 84 / 103 → 78 / 96 | 23.7 → 23.6 | 2.28 → 2.27 |

Phone-side variation matters. For each distinct matched timestamp, take the last completed encoder input and subtract the footage timestamp on the phone clock. The median interval before encoding changed from 51 to 70 ms on PengVIn Fold7 and from 58.5 to 68 ms on PengVIn REDMAGIC. On Vodka it changed from 51 to 36 ms on Fold7 and 56 to 66 ms on REDMAGIC. These times precede the receiver. The fastest cross-device clock probes took 22.6–31.4 ms. Match coverage was 86.0–86.8% on PengVIn Fold7 and 97.8–100% elsewhere.

## Host conditions

Available RAM stayed above 11.8 GiB in all eight primary windows. System-wide full memory pressure totaled 104–146 ms per minute, down from about 683 and 1,670 ms per minute in the [previous Vodka runs](adaptive-090-receiver.csv). Swapping continued. Median Vodka frame time was 23.45–23.65 ms for both versions, compared with about 31 ms previously. Multiple conditions changed across campaigns. Only the two versions within this campaign used matched instrumentation and background load.

All four arrival gaps over 100 ms occurred on REDMAGIC. In three, a similar gap was already visible between sender calls. The fourth included a short burst. Maximum host socket wait was 1.57 ms or less. The controlled pause tests deliberately target the queue separately from these natural events.

## Receiver

The UDP socket reader still authenticates and assembles pictures independently of the publisher. The publisher owns decoder order and sends one authenticated response per published picture. The native relay now keeps up to four complete pictures in sequence, spanning at most 100 ms of sender timestamps. That limits the pending encoded payload to 2 MiB, separate from one in-flight picture and one incomplete assembly. The queue lock never covers a game call.

We conservatively treat every predicted picture as a potential reference. A fresh IDR (instantaneous decoder refresh) picture can replace the pending chain. A sequence discontinuity, capacity overflow or excess timestamp span discards the backlog. The publisher observes the jump and refuses dependent pictures until an IDR arrives. A decoder refresh response also keeps that gate closed. The independent 100 ms relative transit deadline still applies when taking a picture for publication. The queue cannot recover missing network fragments. TCP, encryption, the sender and Auto selection thresholds are unchanged.

## Method

The control was the single pending slot from `0088c17`. A lab-only native relay overlay selected the old or new receiver once per UDP session, with the same timestamp probes and game binaries. Each phone ran the same timestamped 25 fps [moving camera replay](camera-latency.md) through MediaProjection and hardware AVC. Both games ran in private 1920 × 1080 sessions with the Android tile visible. Vodka used Proton, single-queue VKD3D and direct D3D12 presentation. Each game stayed open across its four primary windows.

Both endpoints used the existing router Wi-Fi. We checked the route, relay peer and empty ADB forward and reverse lists. REDMAGIC used USB instrumentation. Fold7 used wireless ADB with buffered codec logs and router pings. Three phone clock probes ran at each boundary. The desktop recorder decoded the stripe as it captured each sample and retained only the timestamp and contrast in RAM. This eliminates the growing raw RGB strip at a small CPU cost.

Each window lasted 60 seconds, followed by a separate 11-second recovery check. On Vodka the order was Fold7 new, REDMAGIC old, Fold7 old, REDMAGIC new. On PengVIn it was Fold7 old, REDMAGIC new, Fold7 new, REDMAGIC old. The local model was stopped throughout these eight windows. Four preliminary PengVIn windows, one preliminary Vodka window and one window overlapping model shutdown are excluded.

Each recovery check inserted three 93 ms publisher sleeps after successful AVC replies, at least 84 picture numbers apart. The network and reader continued operating. This induces publisher backpressure, not over-the-air loss. Timing stops at a successful game response, so it measures decoder-path recovery, not physical screen refresh. Neither the mode selector nor the pauses are in the shipped code.

Frame age includes repeated desktop observations and starts at the replay timestamp. Output to visible is measured from hardware encoder output to the first matching compositor capture. Desktop frame times come from the HUD or window title. Bandwidth counts incoming TLS bytes and UDP payload. Clock asymmetry, different sampling rates and unmatched observations affect estimates. These measurements exclude live sensor delay, touch latency, battery drain and physical scanout.

[Timing and bandwidth](recovery-090-wifi.csv) · [Receiver and pressure](recovery-090-receiver.csv) · [Stalls](recovery-090-events.csv) · [Controlled pauses](recovery-090-pauses.csv) · [Vodka submission](recovery-090-presentation.csv) · [Reproduction](../scripts/benchmark/README.md#bounded-memory-recording-and-recovery-checks)
