# Android tile transport and Vodka presentation in 0.9.0

The largest measured improvement was the REDMAGIC on PengVIn. Its p95 frame age fell from 455 to 200 ms, with fewer concurrent network stalls. Both PengVIn trials showed lower post-encode latency, alongside 0.6–1.1 ms higher median desktop frame times. The Fold7 showed lower frame age on Vodka. REDMAGIC frame age on Vodka was nearly unchanged at the median and worse at p95. There is no clear reduction in Vodka's typical post-encode latency or game frame time. The bounded window limits queued work but cannot prevent a stalled TCP stream from holding up later pictures.

## Moving camera results

Each cell compares baseline → tuned. Times are in milliseconds. Frame age includes repeated pictures. The post-encode column counts each observed picture once.

| Game | Phone | After encode p50 | After encode p95 | Age p50 | Age p95 | Desktop p50 | Mbit/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vodka | REDMAGIC | 119.0 → 124.3 | 156.0 → 170.8 | 208.4 → 206.9 | 257.3 → 276.2 | 34.0 → 34.3 | 2.056 → 2.139 |
| Vodka | Fold7 | 116.6 → 119.1 | 163.7 → 161.2 | 214.4 → 193.1 | 296.8 → 257.3 | 34.9 → 33.7 | 2.112 → 2.061 |
| PengVIn | REDMAGIC | 80.6 → 70.6 | 123.5 → 106.2 | 174.4 → 163.2 | 455.1 → 199.9 | 15.2 → 15.8 | 1.956 → 2.165 |
| PengVIn | Fold7 | 63.0 → 56.5 | 86.7 → 83.1 | 140.0 → 129.6 | 180.3 → 161.1 | 14.1 → 15.2 | 2.177 → 2.13 |

## Where Vodka spends time

We repeated the tuned Vodka tests with a lab relay recording the times of request body completion and game reply. We joined displayed stamps to the encoder output, then matched by encoded length within one second, dropping ambiguous matches and units that grew when codec headers were attached. Times below are p50 / p95 in ms on the matched subset. Percentiles of separate stages do not add up to the total percentile.

| Handset | Matched | Encoder output to relay body | Relay body to game reply | Game reply to first capture |
| --- | ---: | ---: | ---: | ---: |
| REDMAGIC | 420 | 13.7 / 24.7 | 4.5 / 9.0 | 98.6 / 133.3 |
| Fold7 | 403 | 23.6 / 43.5 | 4.0 / 8.0 | 99.6 / 134.0 |

The final interval dominates typical latency. It includes script scheduling, texture upload, game rendering, compositor and capture timing. The game confirms publication before presentation. The separate traces measured 209.6 / 324.7 ms age on REDMAGIC and 202.9 / 270.0 ms on Fold7. The REDMAGIC repeat reached 941 ms. The shorter worst pause in the first tuned run did not hold on repetition.

## Stall investigation

* In the interrupted PengVIn baseline the REDMAGIC stopped delivering new pictures about four seconds into the window. A phone ping took 4,825 ms while the router stayed below 4 ms. Wi-Fi history showed approximately −57 to −58 dBm on 6935 MHz around the outage. The tile's three-second lease expired. That trial has no valid whole-window bitrate. The comparison uses the complete repeat and retains the interruption in the CSV.
* The baseline Vodka REDMAGIC run had a 545 ms gap between observed pictures near a 310 ms phone ping and 822 retransmitted desktop bytes. In the tuned trace a 9,646-byte unit spent about 702 ms between encoder output and relay receipt. Phone RTT reached 496 ms near that gap, with the gateway below 4 ms and another 822 desktop bytes retransmitted. The game replied in 4 ms once it had the body.
* In the Fold7 trace a 9,782-byte unit took 558 ms to reach the relay. Nearby phone and gateway replies were below 7 ms, and the game replied in 3 ms. ICMP alone misses some stalls. The traces localize the long outliers to the interval from codec output through the phone worker, TLS and network to relay receipt. They do not distinguish handset scheduling, radio behavior, access point buffering or TCP loss in the upload direction.

## Functional checks

On Vodka the paused REDMAGIC picture stayed visible in 59 of 59 captures across 4.02 seconds. Only 1,596 bytes arrived. For a separate test a lab relay deliberately corrupted AVC payloads. Two 422 replies were followed by successful JPEG uploads on the same connection, with 42 distinct visible timestamps in three seconds. Neither the corruptor nor relay timing probes ship.

## What changed

The previous surface encoder (`0cc1903`) waited for a response after every access unit. Android now coalesces each typical request into one buffered write and can send a second AVC picture before reading the first reply. A third cannot pass until the oldest reply arrives. A quiet source drains the last reply. A 422 drains any follower before JPEG resets the decoder. Authentication, the three-second lease, ordered delivery and stop-on-disconnect remain in force. The app never resends uncertain uploads. During motion an empty capture poll arms a wakeup for the next image.

Both ports reuse a displaced RGBA buffer only when it has no other readers. The game still sees just the newest published picture. Vodka skips forward capture barrier inspection while the Android tile owns the phone. GameUI supplies visibility then. Submission and fence handling continue. After attachment the script repaints changed pictures immediately and refreshes still pictures every eighth tick. Ownership, call, close and expiry checks continue on every tick.

## Measurement

Each pair used 30 seconds of the same [Parkrun replay and test clock](camera-latency.md) on a physical Fold7 and REDMAGIC NX769J. The 25 fps moving camera footage was prerecorded. Only the test player was shared with Android's one-app picker. Both phones used the Qualcomm `c2.qti.avc.encoder` and the same surface encoder at 512 × 1024. Preview builds logged test stripes and codec timestamps. Production builds omit the probes.

The game ran in a private 1920 × 1080 session with the Android tile open during gameplay. Vodka used VISE under Proton. Both games used a separate native relay with pinned TLS on TCP 53317. Each run checked the phone's wlan0 route to the PC, the desktop socket peer and empty ADB forward and reverse lists. ADB handled setup, control and measurements. We reversed handset order for the main tuned runs. These are short sequential comparisons, with variation in game load and network conditions.

The [CSV](transport-090-wifi.csv) includes p50 and p95 values in ms, bandwidth in decimal Mbit/s, minimum clock probe RTT, capture duration and sample counts. Pings target the phone and router at 200 ms intervals. The TCP samples at about 100 ms intervals track retransmitted bytes on the **desktop** socket. They cannot count every Wi-Fi retry or phone upload loss. Ping maxima use replies received within the measurement window.

* **After encode** starts at hardware output and ends at the first observed desktop capture per matched stamp. This includes transport, decoder, game presentation and sampling.
* **Age** starts at Android drawing the source picture and includes repeated desktop observations. A retained picture can get much older during a stall even if the next fresh picture arrives quickly.
* **Desktop** is median frame time from the title or HUD during the run. It includes differences in world load. There was no synchronized idle control.
* The shortest of three Android uptime probes aligns clocks by midpoint. Captures use their own midpoint and a stripe contrast margin of at least 25. Clock asymmetry, uptime rounding, rejected samples and capture cadence limit precision. The measurements exclude physical display scanout, touch and sensor latency. Millisecond-scale differences are inconclusive.
