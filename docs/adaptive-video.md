# Adaptive H.264 transport and Vodka presentation

See the [controlled follow-up](recovery-video.md) for the revised receiver and lower-memory comparison.

## Choosing a transport

In **Share to game**, enable **Use hardware H.264 for motion**. New installs use **Auto**. Existing preferences are preserved. To opt in after an earlier preview saved a TCP or UDP choice, explicitly select Auto.

- **Auto** probes encrypted UDP at motion onset. It monitors the sequence numbers and status codes of authenticated replies. A window of 48 replies counts as poor if it includes at least two distinct refresh incidents or five replies with a sequence jump. Two consecutive poor windows trigger TCP. One healthy window clears the streak. An isolated gap can indicate a lost acknowledgement or a skipped picture, so this is not a packet loss estimate.
- A run of consecutive authenticated refresh responses counts once, even if it crosses a window boundary. During motion, 120 ms without feedback on outstanding video can prompt a new independent picture. The first retry is eligible after 90 ms and subsequent retries after 180 ms. See the [repeated in-game measurements](steady-video.md).
- If encrypted UDP fails or stays unhealthy, the phone sends a reliable JPEG and restarts H.264 on pinned TLS over TCP. During motion it can retry UDP after 30 seconds, then 60 seconds, then 120 seconds between attempts for that share. A retry drains outstanding requests, sends a still and starts a fresh encoder with new session keys if negotiation succeeds. A relay without a UDP offer stays on TCP.
- **Prefer encrypted UDP** retains the previous opt-in policy. It requests refreshes during short stalls and falls back to TCP for the rest of the share after a hard failure. **TCP only** skips the UDP probe. JPEG, control and pairing always use TLS.

Auto responds to delivery trouble. It has no phone model table, parallel test stream or estimate of which protocol would have lower display latency on a healthy path.

## In-game measurements

**All four normal runs stayed on encrypted UDP.** The failover check below verified both transitions. These runs do not establish a latency advantage over forced TCP or an improvement in Vodka display latency.

All timings in the table are milliseconds. Each pair is median / p95.

| Game | Phone | Output to visible | Frame age | Oldest | Desktop frame time | Mbit/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 49.6 / 72.4 | 126.3 / 161.3 | 205.8 | 16.7 / 20.0 | 2.21 |
| PengVIn | REDMAGIC | 58.9 / 81.1 | 148.9 / 188.5 | 298.8 | 17.1 / 20.8 | 2.30 |
| Vodka | Fold7 | 96.8 / 126.9 | 167.1 / 211.5 | 507.2 | 31.1 / 42.8 | 2.19 |
| Vodka | REDMAGIC | 103.7 / 131.5 | 196.0 / 239.5 | 353.0 | 31.0 / 39.9 | 2.29 |

Matched observations ranged from 86.76% for Fold7 on PengVIn to over 99% for the other three. The fastest of six clock probes per window ranged from 21.71 to 33.11 ms. There were 0, 5, 22 and 133 observations above 250 ms respectively. Consecutive observations of one stall contribute multiple times.

## Where Vodka spent time

Uploads now remain mapped for the lifetime of each D3D12 resource. The renderer prefers the last submitted slot if its fence has completed. It fills the 512 × 1056 texture in 64 contiguous copies instead of copying 1,056 individual rows. Non-direct queues skip the upload lock. Selection still happens just before ExecuteCommandLists. A newer revision arrived between recording and submission in 513 of 3,773 Fold7 submissions and 391 of 3,829 REDMAGIC submissions.

The local changes did **not** show a clear timing win. The probe measures CPU frame selection and upload preparation, including any previous unmap cost. It excludes resource mapping at command recording, the GPU copy, queue execution and desktop capture. Numbers below compare the two earlier UDP runs against Auto. Times are milliseconds.

| Phone | Earlier prepare median | Auto prepare median | Earlier prepare p95 | Auto prepare p95 | Earlier output to visible median | Auto output to visible median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Fold7](fold7-usb-wifi.csv) | 0.670 / 0.640 | 0.704 | 1.195 / 1.178 | 1.191 | 92.3 / 84.0 | 96.8 |
| [REDMAGIC](ram-090-wifi.csv) | 0.437 / 0.393 | 0.706 | 0.953 / 0.927 | 1.161 | 77.1 / 76.3 | 103.7 |

The prior Fold7 runs used USB instrumentation. The prior REDMAGIC runs used the default queue configuration with a 28.2 ms median game frame time. During the new Vodka windows, the host recorded 1.37 s and 3.34 s of full memory pressure respectively. Swap filled during the Fold7 run. Different host load, queue settings and instrumentation preclude a controlled before/after claim. The sub-millisecond median preparation time accounts for little of the total observed delay.

## The 507 ms Fold7 observation

At about 34 seconds on Vodka, three pictures (932–934) began arriving within 0.1 ms after a 112 ms gap. The relay completed assembly of 933 and 937 but replaced both pending pictures before publication. The decoder path returned six refresh responses between accepted pictures 932 and 941. The game kept submitting revision 939 roughly every 30 ms until the next usable picture arrived. This episode involved a burst and a broken prediction chain. It did not require a GPU submission stall or prove over-the-air loss. Auto tolerated this isolated episode.

Across all four windows, the longest measured host socket wait was 1.66 ms or less. Among consecutive Fold7 pictures sent at least 20 ms apart, 2 of 2,973 on PengVIn and 7 of 2,980 on Vodka arrived within 10 ms of their predecessor. These counts use the [existing spacing method](fold7-usb.md). Buffered wireless ADB was the only Fold7 configuration tested here, so the cause of any difference from earlier runs remains uncertain.

## Forced recovery check

In a separate PengVIn run on REDMAGIC, a test relay marked every twelfth UDP picture as having a dependency gap until the first switch. This exercised the decoder refresh path and real authenticated feedback. The test deliberately caused eight gaps. The relay accepted 85 initial UDP pictures, 729 TCP pictures and 241 pictures on the second UDP connection. The first TCP acceptance came 4.147 s after the initial UDP receiver started. The first accepted picture on the new UDP session came at 34.238 s. Gaps between consecutive accepted AVC pictures across the switches were 267 and 324 ms. JPEG transition frames are excluded, so those intervals do not measure a visible freeze. The fault injection was confined to this test relay. [Control results](adaptive-090-control.csv)

## Method and limits

- One 120-second window per phone and port with the timestamped [Parkrun camera replay](camera-latency.md) at 25 fps and hardware AVC. PengVIn ran REDMAGIC then Fold7. Vodka ran Fold7 then REDMAGIC. The games ran in isolated 1920 × 1080 sessions. Vodka used Proton, `VKD3D_CONFIG=single_queue` and verified direct D3D12 presentation.
- Both phones and the PC used the existing Wi-Fi router. Each window checked the Android Wi-Fi route, the connected relay peer and empty ADB forwarding and reverse lists. REDMAGIC used USB ADB. Fold7 used wireless ADB. The phones buffered codec logs and router ping results until after timing. Clock probes ran at the boundaries. Desktop ping and transport sampling continued during recording.
- The [RAM recorder](../scripts/benchmark/README.md) sampled the in-game phone. Age includes repeated sightings and starts at the replay timestamp. Output to visible starts at the hardware encoder output and ends at the first matched desktop capture. Desktop timings come from the HUD or window title. Throughput counts incoming TLS bytes and UDP payloads. Probe asymmetry, sampling cadence and unmatched observations limit precision. These runs do not measure physical scanout, live camera sensor latency, touch latency, battery use or incremental game cost versus a no-stream baseline.

[Per-run metrics](adaptive-090-wifi.csv) · [Receiver and system measurements](adaptive-090-receiver.csv) · [Stall events](adaptive-090-events.csv) · [Picture spacing](adaptive-090-bunching.csv) · [Vodka submission timings](adaptive-090-latches.csv)
