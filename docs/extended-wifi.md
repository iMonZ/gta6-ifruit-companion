# Extended Wi-Fi measurements and Vodka presentation in 0.9.0

**UDP stayed active through all four 90-second UDP comparison windows.** In the [earlier test](datagram-video.md), both phones switched to TCP during their first 30-second Vodka windows. That is encouraging evidence for recovery, with different workloads and radio conditions across tests. Keep TCP as the default. The Fold7 saw the largest median improvement on Vodka, while REDMAGIC on Vodka ran faster on TCP and still saw a frame reach 936 ms on UDP.

## 90-second camera replay

Each arrow compares TCP → encrypted UDP enabled. All durations are milliseconds. Output to visible starts at hardware encoder output and ends at the first desktop observation of a matched picture. Frame age starts at the timestamp in the replay and includes repeats. [Full measurements](extended-090-wifi.csv)

| Game | Phone | Actual video | Output p50 | Output p95 | Age p50 | Age p95 | Age p99 | Worst age | Desktop p50 | Mbit/s |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | UDP | 62.7 → 58.5 | 103.9 → 99.9 | 143.9 → 139.0 | 219.7 → 215.6 | 264.3 → 313.1 | 424.0 → 542.2 | 16.8 → 17.2 | 2.024 → 2.255 |
| PengVIn | REDMAGIC | UDP | 60.5 → 60.2 | 85.3 → 86.4 | 146.1 → 145.9 | 195.3 → 185.1 | 240.0 → 201.3 | 509.6 → 263.6 | 17.0 → 17.5 | 2.249 → 2.288 |
| Vodka | Fold7 | UDP | 99.5 → 75.3 | 138.0 → 111.0 | 162.1 → 154.5 | 242.0 → 235.7 | 481.1 → 314.4 | 856.0 → 407.2 | 27.5 → 27.5 | 1.997 → 2.257 |
| Vodka | REDMAGIC | UDP | 69.4 → 78.2 | 96.5 → 100.6 | 155.6 → 174.5 | 198.2 → 213.9 | 235.8 → 232.4 | 671.1 → 936.4 | 22.75 → 27.05 | 2.243 → 2.284 |

## Where the receiver waited

The first two timing columns separate a silence at the kernel from time a packet spent waiting to be read. The last two columns count pictures. Replacing a pending picture is one way to trigger a refresh. [Receiver measurements](extended-090-receiver.csv) and [individual gaps over 100 ms](extended-090-events.csv)

| Trial | Longest arrival gap (ms) | Longest socket wait (ms) | Socket p99 (ms) | Arrival gaps >100 ms | Pending replaced | Refresh replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ext-r-udp | 107.129 | 75.177 | 0.573 | 2.0 | 1 | 1 |
| ext-f-udp | 202.522 | 3.012 | 0.848 | 57.0 | 38 | 101 |
| ext2-r-udp | 102.144 | 20.879 | 0.544 | 1.0 | 0 | 3 |
| vod-ext-f-udp | 193.187 | 193.628 | 1.438 | 56.0 | 35 | 135 |
| vod-ram-r-udp | 96.049 | 0.866 | 0.377 | 0.0 | 0 | 3 |
| vod-ext-r-udp | 102.02 | 724.419 | 233.382 | 1.0 | 0 | 31 |

* **Fold7.** During 52 of 57 PengVIn arrival gaps over 100 ms and 51 of 56 on Vodka, the phone produced at least two encoder outputs. Most of these gaps therefore cannot be explained solely by the encoder stopping. PengVIn had a maximum socket wait of just 3.0 ms. Vodka also had four separate host wait clusters over 100 ms. A replaced pending picture counts as a sequence gap downstream even when every datagram arrived.
* **REDMAGIC.** On Vodka, the main UDP window had one arrival gap over 100 ms, yet 392 packets waited more than 50 ms for a read. Its longest packet wait was 724 ms. During the surrounding 730 ms cluster the phone produced 19 pictures. The largest gap in Vodka submissions overlapping that interval was 28 ms, and neither ping target exceeded 11 ms. The relay's slowest successful video request to the game took 15 ms across the window. The desktop capture loop also had a 674 ms pause between finishing one capture and starting the next. This creates an observation gap in the frame-age data. The host contributed to the delay. These measurements cannot distinguish a scheduling, driver or storage fault.
* The REDMAGIC UDP run on Vodka had a slower game frame time than its TCP baseline. The Fold7 TCP window on Vodka also had a 61 ms minimum clock probe round trip versus 26 ms on UDP. Clock asymmetry could account for some of the timing difference. The latency and bandwidth comparisons reflect one measured window per condition.

### Storage control

We repeated REDMAGIC UDP on Vodka for [90 seconds with memory-backed storage](extended-090-control.csv) for desktop captures, timing samples, codec logs, pings and relay trace output. The game and VISE logging stayed in place. The maximum wait after the kernel timestamp was **0.866 ms**, down from 724.419 ms. Maximum observed age fell from 936.4 to 354.2 ms. Median output to visible increased from 78.2 to 83.5 ms while desktop frame time went from 27.05 to 27.6 ms.

The disk-backed measurement wrote the captured images and per-packet trace synchronously. Their overlapping gaps and the change in the repeat make measurement I/O a plausible contributor to extreme waits. The release relay omits those trace writes. One sequential repeat cannot separate storage, memory pressure, network variation and scheduling. A repeatable investigation should keep logs off the hot path and alternate the two storage conditions. No network settings changed for the control.

## Vodka queue submission

Each row covers direct texture submissions in one timed window. Changed counts revisions that advanced after command recording. The new schedule could use those pictures in that draw. [Submission timings in microseconds](extended-090-submit.csv)

| Trial | Submissions | Changed | Record to submit p50 (ms) | p95 (ms) | Sampling and write p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| vod-ext-f-tcp | 3178 | 645 | 7.484 | 23.586 | 0.933 |
| vod-ext-f-udp | 3227 | 722 | 7.142 | 21.901 | 0.926 |
| vod-ext-r-tcp | 3829 | 781 | 5.934 | 17.811 | 0.930 |
| vod-ext-r-udp | 3245 | 782 | 8.692 | 23.903 | 0.976 |
| vod-ram-r-udp | 3152 | 709 | 4.595 | 23.019 | 0.966 |

Across the four comparison windows, 2,930 of 13,479 submissions (21.7%) saw a newer revision than at command recording. Each recorded copy could sample that newer picture before the draw reached the GPU. This count measures scheduling opportunities. It does not establish a specific end-to-end improvement. The RAM control is excluded from that total.

## Controlled recovery on Vodka

In two separate sessions the test relay paused the authenticated reader at picture 130 for 475 ms and discarded every UDP picture from 280 onward. Times end at the game reply. They exclude subsequent rendering. [Recovery measurements](extended-090-recovery.csv)

| Phone | Measured pause (ms) | First accepted UDP after resume (ms) | Accepted UDP before cutoff | First accepted TCP after cutoff (ms) |
| --- | ---: | ---: | ---: | ---: |
| REDMAGIC | 476 | 69 | 136 | 1191 |
| Fold7 | 475 | 58 | 134 | 1221 |

## What changed

**Vodka.** The render hook reserves a fence-safe upload slot when it records the texture copy. It chooses the newest revision just before that list goes to `ExecuteCommandLists`. This lets a picture that finished decoding between those two events make the pending draw. An unchanged revision skips the CPU copy. A closed or replaced owner clears the pending buffer before submission. The same verification of the private phone texture, queue fences and VISE fallback remain in force.

**Receiver.** The authenticated datagram reader can keep assembling pictures while the prior picture waits on the game. One pending picture can be replaced. A single publisher owns decoder order and feedback. It checks sequence numbers *after* this queue. A skipped dependency requires a fresh IDR. The freshness check still runs immediately before the game request.

**Android.** A batch of stale replies triggers one keyframe request. During recovery the app requests another at most once every 180 ms. At 300 ms without feedback it proactively requests an independent picture. At 850 ms without feedback on outstanding pictures, or 900 ms of failed refreshes, it switches to the pinned TCP connection. The 250 ms startup probe, reliable JPEG at handoff, and restart with a new AVC encoder are unchanged. A sustained outage can take longer to recover than with the previous 350 ms cutoff.

## Method and limits

* Each main window targeted 90 seconds of in-game Android sharing at 1920 × 1080 on PengVIn or stock Vodka with VISE under Proton. The physical Fold7 and REDMAGIC shared only a timestamped replay of the same moving [Parkrun camera sequence](camera-latency.md), at 25 fps using hardware H.264. This excludes live sensor delay, touch and physical scanout. We checked each Wi-Fi route, the peer on the host and empty ADB forward and reverse lists. ADB handled setup and timing. Phone and router pings sampled the route every 200 ms.
* PengVIn ran REDMAGIC UDP, Fold7 TCP, REDMAGIC TCP and Fold7 UDP, then repeated REDMAGIC UDP. The first phone log rotated, so the repeat is used for the full comparison. Both runs are retained in receiver statistics. Vodka ran REDMAGIC TCP, Fold7 UDP, REDMAGIC UDP and Fold7 TCP. The TCP baseline includes the scheduling change on Vodka. Comparing [earlier 30-second windows](datagram-video.md) with these longer runs cannot isolate its effect. Game load and radio conditions varied. There was no idle control or battery measurement.
* Both modes used the same preview APK and Linux relay with timing probes. We sampled the in-game texture through desktop captures, selected the minimum round-trip of three phone clock probes, aligned their midpoints, and checked the stripe against encoder input timestamps. The reader locates the colored borders, fits the cell centers to contrast, requires a margin of 25 and rejects negative ages. There is no upper age cutoff. Timing accuracy depends on clock asymmetry and capture cadence. The CSV includes sampling coverage, clock round-trip and frame counts. Desktop frame times come from the game HUD or window title. Receive bandwidth counts encrypted UDP payloads and incoming TLS bytes, excluding link headers, radio retries and return traffic.
* The receiver trace uses Linux socket receive timestamps on authenticated fragments. Kernel arrival is the network stack's timestamp, which can follow radio or driver buffering. The difference to the read timestamp also includes scheduling of the Go reader. Gaps before kernel arrival can originate anywhere from phone capture and sending through the host driver. Encoder outputs during a gap help narrow that range but do not establish when the phone sent packets. Ping replies and host Wi-Fi counters cannot locate a queue conclusively.
* The temporary Vodka probe compared revisions at command recording and submission and measured time using the performance counter. It added a read-only revision lookup and timing logs. The release build omits the probes. The measured interval does not include GPU execution or desktop composition.
