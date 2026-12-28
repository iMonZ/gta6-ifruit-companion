# Capture scheduling, Vodka uploads and wireless recovery

## What changed

Android's sharing worker now runs at display priority. While motion is active, an arriving GPU picture may start up to 8 ms before the next 33 ms deadline. The next deadline includes the borrowed time. A pause clears unused credit. Only changed pictures advance this schedule. Static checks and the original ImageReader fallback retain their timing.

During uninterrupted movement, a sender with outstanding UDP pictures can request a keyframe after 120 ms without authenticated feedback, down from 300 ms. A first negative acknowledgement still triggers immediate recovery. The first retry is eligible after 90 ms, with later attempts spaced by at least 180 ms. Repeated refresh responses while waiting for the same keyframe count as one incident when Auto evaluates connection quality. The 850 ms silence and 900 ms unsuccessful recovery limits still trigger fallback. Unit tests exercise silence, backoff, reset, a burst spanning two windows and sustained failures.

On Vodka, the first candidate wrote aligned cache lines into mapped D3D12 upload buffers with streaming stores. Changed pictures still took 748–795 µs median to prepare at submission. The final code retains the portable row copy and moves eligible uploads off the render thread.

A notification after AVC publication schedules at most one background job. The job takes the newest picture for the current tile owner and uses an existing mapped buffer only if the GPU fence has completed and no command list has it reserved. Recording skips buffers being prepared. The worker releases the renderer lock during the copy and invalidates its revision if the owner changed. At submission Vodka rechecks the newest revision. It can reuse prepared pixels, copy a fresher image immediately or blank a revoked frame. The worker never queues a series of decoded images.

## Test setup

Each game ran in its own private 1920 × 1080 session, staying open across four windows. Both phones replayed the same 25 fps [Parkrun camera footage](camera-latency.md) in the test player. Video traveled through the existing Wi-Fi router, with a WLAN route, a matching relay connection and empty ADB forwarding and reverse lists checked before each window. REDMAGIC used USB instrumentation and Fold7 used wireless ADB. Both buffered logs until after sampling. The host recorded decoded timestamp strips in RAM with the local model paused. Vodka used Proton with single-queue VKD3D and direct D3D12 presentation.

The same instrumented Android build ran throughout. PengVIn A and B repeat the new sender and unchanged renderer. Vodka A and B use the streaming-store candidate. Vodka C and D repeat the final background upload implementation after restarting the isolated game. The order was REDMAGIC then Fold7 for each PengVIn pair and Fold7 then REDMAGIC for each Vodka pair. The [previous GPU results](gpu-video.md) were single one-minute observations. Comparison with them is historical, without matched radio conditions or replay phase. The lab preview samples one GPU scanline for timestamp matching and logs extra scheduling events. The release omits these probes.

## Repeated in-game measurements

Each row represents a separate two-minute window. All times are milliseconds. Entries with two numbers show median / p95. Frame age includes repeated desktop observations. Encoded output to visible uses the first matching observation. Encoder input starts at submission to the hardware codec. The replay clock starts in the player, before Android composition.

| Game | Phone | Run | Auto used | Replay to encoder input | Output to visible | Frame age | Maximum | Matched | Desktop median | Mbit/s |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | A | UDP | 23.0 / 24.0 | 50.2 / 69.6 | 91.7 / 115.8 | 256 | 79.5% | 15.2 | 1.941 |
| PengVIn | Fold7 | B | UDP | 14.0 / 16.0 | 56.8 / 77.1 | 90.6 / 115.4 | 156 | 77.25% | 15.5 | 1.936 |
| PengVIn | REDMAGIC | A | UDP | 45.0 / 58.0 | 55.4 / 75.6 | 128.9 / 163.8 | 198 | 99.98% | 15.4 | 2.076 |
| PengVIn | REDMAGIC | B | UDP | 41.0 / 48.0 | 55.3 / 75.4 | 124.2 / 156.0 | 199 | 99.98% | 15.9 | 2.075 |
| Vodka | Fold7 | A | UDP | 15.0 / 17.0 | 81.0 / 101.4 | 117.4 / 145.5 | 182 | 98.94% | 24.2 | 1.92 |
| Vodka | Fold7 | B | UDP | 14.0 / 23.0 | 77.5 / 98.0 | 114.1 / 143.9 | 207 | 99.22% | 24.7 | 1.94 |
| Vodka | Fold7 | C | UDP | 23.0 / 24.0 | 72.9 / 93.0 | 116.5 / 143.7 | 190 | 99.45% | 23.6 | 1.942 |
| Vodka | Fold7 | D | UDP | 22.0 / 24.0 | 76.0 / 95.7 | 114.7 / 142.2 | 224 | 99.76% | 23.6 | 1.957 |
| Vodka | REDMAGIC | A | UDP | 41.0 / 46.0 | 74.1 / 97.0 | 142.3 / 177.9 | 291 | 99.94% | 24.0 | 2.091 |
| Vodka | REDMAGIC | B | UDP | 42.0 / 57.0 | 81.8 / 105.2 | 154.4 / 191.9 | 292 | 99.96% | 24.1 | 2.094 |
| Vodka | REDMAGIC | C | UDP | 43.0 / 58.0 | 79.5 / 98.0 | 154.3 / 190.3 | 438 | 99.89% | 23.7 | 2.101 |
| Vodka | REDMAGIC | D | UDP | 41.0 / 50.0 | 79.1 / 101.0 | 149.0 / 181.8 | 311 | 99.91% | 23.8 | 2.077 |

Available memory stayed at or above 11680 MiB. System-wide full memory pressure totaled 213–697 ms per two-minute window. Swapping continued.

## What the timings show

**Capture.** REDMAGIC started 385–424 changed pictures per run less than 32 ms after the prior changed picture. Fold7 did so 1–17 times. The median delay from the Android frame callback to worker start was 0.06 ms on REDMAGIC and 0.02 ms on Fold7. Even the REDMAGIC p95 stayed at or below 0.24 ms. From callback through GPU comparison took about 2.5 ms median on REDMAGIC. Replay to encoder input still took 41–45 ms median across its runs. Most of that delay precedes processing on the sharing worker. These measurements cannot separate player rendering, Android composition and virtual display delivery. The previous GPU run measured 41–42 ms, so the change did not establish a lower median for REDMAGIC.

**Presentation.** The final four Vodka windows measured 2 µs median and 530–566 µs p95 for changed-frame preparation at submission, down from 748–795 µs median and 1,162–1,189 µs p95 in A and B. This measures the remaining work on the render thread. The background copy still has a cost. Each final window selected 468–638 pictures newer than the revision observed when recording the command list. Desktop frame time decreased slightly in the later session. Fold7 saw a lower output-to-visible median in C and D, but overall frame age did not consistently improve across both phones. The first attempted restart ended before plugin initialization appeared in the log. A restart with a fresh copy of the original shader cache succeeded. The cause remains unknown. Neither launch was included in the timed measurements.

**Delivery.** All 12 windows stayed on encrypted UDP. The relay recorded no published sequence discontinuity. There were 24 refresh replies in seven groups. The game accepted a new picture 37–196 ms after the first refresh reply (median 62 ms). In Vodka C on REDMAGIC, six refresh replies in two batches preceded acceptance, with maximum age of 438 ms near 64.7 s. This was separate from the 117 ms packet arrival gap at 115.5 s. The runs show recovery under ordinary Wi-Fi variation. There was no simultaneous old-policy control, deliberate loss or TCP fallback in these windows.

**Coverage.** On PengVIn with Fold7, the marker fell below the contrast threshold in 1,051 and 1,176 samples. Lowering the threshold from 25 to 15 while still requiring an exact sender match changed p95 by at most 0.2 ms. The table retains the original threshold. Missing samples could hide stalls. Coverage elsewhere exceeded 98%. All estimates stop at a compositor capture, exclude physical scanout and sensor latency, and depend on clock alignment. Battery and touch response were not measured.

[Frame age and bandwidth](steady-090-wifi.csv) · [Capture](steady-090-capture.csv) · [Scheduling](steady-090-schedule.csv) · [Presentation](steady-090-presentation.csv) · [Refresh replies](steady-090-refresh.csv) · [Stalls](steady-090-events.csv) · [Receiver and memory](steady-090-receiver.csv) · [Reproduction](../scripts/benchmark/README.md#repeated-scheduling-measurements)
