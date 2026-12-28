# Camera Pro over Wi-Fi · December 28, 2026

## What we measured

PengVIn and stock Vodka VISE sent their live game viewfinder to the Fold7 and REDMAGIC 9 Pro simultaneously. Both phones received JPEG pictures over HTTPS and recorded silent 512 × 512 AVC movies. This study covers **game to handset**. See [Android tile tests](flight-video.md) for the opposite direction.

The desktop's TCP default was BBR. We built a [test relay](../scripts/benchmark/build_camera_tcp.py) from the build 25 source. It selected BBR or CUBIC on the timed HTTPS streams only. The production relay, system default and router settings stayed unchanged. A desktop observer subscribed separately via the local relay. Both phones used the router WLAN with no ADB forwarding or reverse mappings. The Fold7 used wireless ADB and the REDMAGIC used USB ADB. The separate Android preview packages used build 25 Java sources and resources.

Both games used packaged plugins on a private display with copies of the game saves, frame generation off and the local model stopped. Vodka ran under Proton Experimental with one graphics queue. Each session left the truck, opened the camera on foot and repeatedly swept the view with the same reversing horizontal inputs at JPEG quality 62. Each sweep ran for about 22 seconds between start and stop commands. The source picture sizes and lighting varied as the view changed. The two phones shared a scene and network, so the two recordings in a window are related.

## Trial order and checks

We alternated the two policies on open connections, waiting at least five seconds between setting the selector and recording. PengVIn started with BBR. Vodka started with CUBIC. We checked the selected algorithm in the Linux socket trace throughout each window. The trace validator rejects a window for a reconnect, changed algorithm, counter reset or an observation gap longer than 500 ms. Switching algorithms did not reset the entire connection or remove time trends.

In Vodka window 3, both desktop socket traces had gaps of about 927 ms. Across an 819 ms pause in the desktop picture observer, successive game publication timestamps advanced by only 22.6 ms. The observer then read many buffered pictures in quick succession. That is evidence of delayed observation. It does not identify why the observers stalled or what each phone displayed. We retained the two recordings and left their socket fields empty. For a balanced comparison we replaced that CUBIC window and the following BBR window with another CUBIC/BBR pair on the same camera route. Those two windows used RAM for both traces. The [raw measurements](camera-tcp.csv) identify the original pair separately.

## Recording results

**Keep the host default.** CUBIC warrants further testing on PengVIn. The Vodka results depend on the window selection and the worst pause grew. These measurements do not justify changing every user's TCP policy.

Each row combines three recordings. Frame rate is the total frame count divided by total duration. **Time beyond 250 ms** counts the portion of each frame interval above 250 ms as a percentage of total clip duration. Lower is better. For example, a 600 ms pause contributes 350 ms. ACK holds are sender observations described below. These times measure different things.

| Game | Phone | TCP | Frames/s | Gaps over 250 ms | Worst gap | Time beyond 250 ms | ACK holds |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | BBR | 18.78 | 20 | 1,100 ms | 4.75% | 10 |
| PengVIn | Fold7 | CUBIC | 20.56 | 13 | 614 ms | 2.75% | 7 |
| PengVIn | REDMAGIC | BBR | 18.51 | 20 | 1,166 ms | 4.89% | 10 |
| PengVIn | REDMAGIC | CUBIC | 20.52 | 14 | 486 ms | 2.41% | 2 |
| Vodka | Fold7 | BBR | 16.37 | 28 | 1,086 ms | 10.97% | 14 |
| Vodka | Fold7 | CUBIC | 16.87 | 23 | 1,420 ms | 8.54% | 10 |
| Vodka | REDMAGIC | BBR | 17.33 | 23 | 677 ms | 5.07% | 2 |
| Vodka | REDMAGIC | CUBIC | 17.84 | 24 | 638 ms | 3.74% | 9 |

Across both phones on PengVIn, time beyond 250 ms fell from 4.82% to 2.57%. Throughput rose from 18.65 to 20.54 frames/s. CUBIC's mean source picture was about 3% smaller. It always ran second within each two-window block. The final BBR block also had fewer long pauses than the first. This limits causal interpretation.

On Vodka, time beyond 250 ms fell from 7.99% to 6.10% in the balanced set. Throughput rose from 16.86 to 17.36 frames/s. The number of changed thumbnail pairs fell from 1,597 to 1,550. Including all eight windows gave **7.17% versus 6.48%** and **17.20 versus 16.95 frames/s**, respectively. CUBIC's higher worst gap persisted and its slight frame rate advantage disappeared.

## Where the delays appeared

We sampled the desktop sending sockets about every 150 ms. An [ACK hold](camera-tcp-holds.csv) spans at least three consecutive samples with data outstanding, no increase in acknowledged bytes and an observed duration over 250 ms. This misses short delays and the unseen edges of longer ones. We required observations no more than 250 ms apart within a hold and excluded Vodka window 3 from the socket analysis. Window 4 had complete socket evidence and is included here.

- During all 29 holds on PengVIn and 39 on Vodka, the desktop observer received at least 8 and 13 timed pictures, respectively. The other phone made some acknowledgement progress in every case.
- That progress was often slow. During the holds, the other connection acknowledged about 27% of its usual byte volume on PengVIn and 45% on Vodka. For each hold, we multiplied its duration by the other connection's average acknowledged bytes per millisecond in that same trial. The percentages divide total observed bytes by the sum of those estimates.
- Across all windows, the largest game publication intervals were 70 ms on PengVIn and 108 ms on Vodka. The largest Android reads took 706 and 913 ms respectively. The largest delays between the end of a read and the next read were 16 and 12 ms. A read includes network delivery, TLS, parsing and thread scheduling.

The stalls can affect both connections while the game keeps publishing pictures. These observations cannot separate forward-path queueing, return-path delays, host scheduling, handset scheduling or radio loss. A TCP hold cannot be assigned to an exact saved frame from these traces.

FFmpeg decoded **11,494 frames in 28 clips** spanning 633 seconds. The recorder reported no queue overflows. Every file contained the initial frame plus all admitted pictures. SHA-256 matched each transferred file against the corresponding handset file. The [reproduction guide](../scripts/benchmark/README.md#live-tcp-congestion-control-comparison-on-linux) covers the test relay, socket checks and timing definitions.
