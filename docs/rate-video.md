# Adaptive AVC bitrate and keyframe size

The Android sender watches delivery pressure and encoded keyframe size during a motion burst. It keeps the existing resolution, hardware codec, one-second requested keyframe interval and JPEG fallback. The fixed-rate control used the previous 1.8 Mbit/s target. Actual transmitted bandwidth includes framing and can differ from the target.

## Sender policy

- Start at 1.8 Mbit/s. On Android 12 or later request constant bitrate and a minimum I-frame quantizer of 35. If configuration rejects the hints, release the codec and retry the original format. The encoder may ignore a hint. See the [Android encoder format keys](https://developer.android.com/reference/android/media/MediaFormat#KEY_VIDEO_QP_I_MIN).
- Reduce the target by 300 kbit/s for a decoder refresh or two consecutive pressure samples. Pressure means at least three unacknowledged UDP pictures after polling or a send taking at least 75 ms. Limit reductions to once per second. Reserve targets below 1.5 Mbit/s for delivery pressure, with a minimum of 900 kbit/s.
- Two successive keyframes larger than 32 KiB request a 150 kbit/s reduction, down to 1.5 Mbit/s. Measure the complete Annex B picture including parameter sets. Send the whole picture and adjust future frames. Never truncate a reference or postpone a requested refresh to satisfy the size budget.
- After four seconds without pressure, restore 100 kbit/s at a time toward 1.5 Mbit/s even on detailed scenes. For further increases require keyframes no larger than 28 KiB and four seconds since the last overload. Space increases by at least three seconds. If a [live bitrate update](https://developer.android.com/reference/android/media/MediaCodec#PARAMETER_KEY_VIDEO_BITRATE) is rejected, continue with the last applied settings and keep refresh handling active.

## Benchmark setup

We compared both ports in private 1920 × 1080 game sessions over the existing Wi-Fi router. Each 90-second window used the same timestamped [moving camera replay](camera-latency.md) at 25 fps, hardware AVC, GPU projection and Auto transport. REDMAGIC used USB instrumentation and Fold7 buffered its logs over wireless ADB. The route and relay connection were checked and the ADB forward and reverse lists were empty. The recorder used RAM while the local model was paused.

PengVIn first ran REDMAGIC fixed, Fold7 pilot, REDMAGIC pilot and Fold7 fixed. The pilot used a minimum I-frame quantizer of 32 and allowed oversized keyframes to drive the target down to 900 kbit/s. This happened on both phones without decoder refreshes. We revised the policy and ran REDMAGIC and Fold7 again in the same game session. Vodka ran Fold7 fixed, REDMAGIC tuned, Fold7 tuned and REDMAGIC fixed. The fixed and tuned conditions thus have one window per game and phone. The two extra pilot runs are retained for diagnosis.

## Results

Auto used encrypted UDP throughout. Each row is one trial. Times are in milliseconds. Frame age runs from the player's draw timestamp to a matching timestamp in the desktop capture, including repeats. Output to visible uses the first observation of each matching frame. Clock alignment uses the shortest of six round trips and the midpoint of each capture. Differences of a few milliseconds are within the uncertainty of this method. These figures do not measure touch latency or physical scanout.

| Game | Phone | Policy | Matched | Frame age median / p95 | Worst | Output to visible median | Desktop frame median | Mbit/s |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | fixed | 78.7% | 95.4 / 120.2 | 265.0 | 52.2 | 15.0 | 1.948 |
| PengVIn | Fold7 | tuned | 79.89% | 89.7 / 112.5 | 134.4 | 47.2 | 14.2 | 1.796 |
| PengVIn | REDMAGIC | fixed | 100.0% | 135.9 / 169.5 | 251.9 | 57.2 | 14.3 | 2.077 |
| PengVIn | REDMAGIC | tuned | 100.0% | 120.9 / 151.7 | 213.5 | 53.6 | 14.5 | 1.733 |
| Vodka | Fold7 | fixed | 99.86% | 113.3 / 143.0 | 177.8 | 72.8 | 24.2 | 1.965 |
| Vodka | Fold7 | tuned | 100.0% | 120.9 / 148.2 | 164.6 | 77.0 | 24.2 | 1.795 |
| Vodka | REDMAGIC | fixed | 100.0% | 149.5 / 186.3 | 276.3 | 77.1 | 24.1 | 2.065 |
| Vodka | REDMAGIC | tuned | 99.88% | 147.6 / 182.0 | 223.1 | 79.4 | 24.1 | 1.739 |

### Keyframes

Sizes are decimal kB. Each UDP packet carries up to 1,160 bytes of picture data. The target range is the requested bitrate observed in the phone logs. The logs cover about 95 seconds including the edges of each 90-second measurement. Write time covers the phone sending the keyframe. Arrivals span the first to last packet timestamp in the desktop kernel for that keyframe. These two intervals overlap.

| Game | Phone | Policy | Target kbit/s | Changes | Keyframe median / p95 | Median packets | Over 32 KiB | Write median (ms) | Arrivals median (ms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | fixed | 1800 | 0 | 42.7 / 62.5 | 37 | 74 / 76 | 2.96 | 0.95 |
| PengVIn | Fold7 | tuned | 1800 | 0 | 25.1 / 27.2 | 22 | 0 / 75 | 1.59 | 0.12 |
| PengVIn | REDMAGIC | fixed | 1800 | 0 | 41.4 / 51.8 | 36 | 73 / 75 | 11.34 | 9.67 |
| PengVIn | REDMAGIC | tuned | 1500–1800 | 3 | 25.7 / 27.9 | 23 | 0 / 75 | 7.43 | 5.58 |
| Vodka | Fold7 | fixed | 1800 | 0 | 41.9 / 62.6 | 37 | 73 / 75 | 3.0 | 1.01 |
| Vodka | Fold7 | tuned | 1800 | 0 | 25.4 / 27.3 | 22 | 0 / 75 | 1.52 | 0.14 |
| Vodka | REDMAGIC | fixed | 1800 | 0 | 40.8 / 51.5 | 36 | 75 / 76 | 11.1 | 9.75 |
| Vodka | REDMAGIC | tuned | 1500–1800 | 3 | 25.8 / 28.0 | 23 | 0 / 75 | 7.25 | 4.86 |

### REDMAGIC SurfaceFlinger

Starting about 12 seconds into each REDMAGIC run, we recorded 12 seconds of [Perfetto FrameTimeline](https://perfetto.dev/docs/data-sources/frametimeline) over USB. The app slice ends when the app has finished its frame. The display slice measures the corresponding SurfaceFlinger frame. We joined them by display token. The projection worker can see a frame before the physical display timeline ends. We matched only replay timestamps falling unambiguously inside one app slice. The last two columns describe that subset. Times are medians in milliseconds.

| Game | Phone | Policy | Stuffed / total | App duration | App end to SF start | SF duration | Matches | SF start to worker | Worker minus display end |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | REDMAGIC | fixed | 720 / 720 | 33.12 | 25.75 | 10.23 | 62 | 3.32 | -6.75 |
| PengVIn | REDMAGIC | tuned | 721 / 721 | 20.6 | 25.64 | 10.24 | 298 | 3.23 | -6.95 |
| Vodka | REDMAGIC | fixed | 721 / 721 | 33.13 | 25.79 | 10.23 | 69 | 3.03 | -7.11 |
| Vodka | REDMAGIC | tuned | 721 / 721 | 20.51 | 25.66 | 10.24 | 299 | 3.01 | -7.15 |

### Vodka GPU timing

The lab plugin sampled every eighth phone texture update. It calibrated the GPU clock against the host performance counter before submission, bracketed the resource barriers and copy with [D3D12 timestamp queries](https://learn.microsoft.com/en-us/windows/win32/direct3d12/timing), and read the results after the slot fence completed. Submission to the first GPU timestamp includes CPU submission work, queued GPU work and any earlier commands in the list. It excludes downstream rendering and scanout. This measures elapsed time to the copy without isolating queue depth.

| Game | Phone | Policy | Valid / probed | Submit to copy median / p95 (ms) | Barriers and copy median / p95 (µs) |
| --- | --- | --- | ---: | ---: | ---: |
| Vodka | Fold7 | fixed | 466 / 466 | 16.36 / 20.1 | 211.16 / 248.24 |
| Vodka | Fold7 | tuned | 464 / 464 | 16.75 / 19.76 | 211.0 / 245.16 |
| Vodka | REDMAGIC | fixed | 465 / 465 | 16.75 / 20.1 | 211.0 / 246.03 |
| Vodka | REDMAGIC | tuned | 466 / 466 | 16.62 / 20.18 | 212.34 / 254.04 |

## Interpretation

**Keyframes and bandwidth.** The fixed encoder produced 295 oversized keyframes out of 302. All 300 tuned keyframes stayed within 32 KiB on this replay. Fold7 kept its original target, so its smaller bursts came from the encoder settings. On each tuned REDMAGIC run the log started at 1.5 Mbit/s and returned to 1.8 in three steps. No dynamic update was rejected. Write times and packet arrival spans fell in all four comparisons. Two fixed windows had a decoder refresh incident each. None occurred in the four tuned windows, although the tuned REDMAGIC Vodka run still had a 110 ms gap between incoming packets. There are too few incidents to establish a recovery rate.

**Android.** The REDMAGIC display ran at 60 Hz. FrameTimeline marked every linked app frame in the four primary traces with buffer stuffing, where the app submits ahead of the display. No linked display frames were marked late. The replay app requests a redraw on every display refresh even though it advances the footage at 25 fps. This is a plausible source of queued frames, and other apps may behave differently. The roughly 26 ms from app completion to SurfaceFlinger start is the most promising target for a player pacing experiment. Projection processing began roughly 3 ms after SurfaceFlinger started, about 7 ms before the display frame ended. Adding the entire display interval to the projection path would double count work.

**Vodka.** Across 1,861 calibrated probes, median time to reach the copy was 16.4–16.8 ms per run. The barriers and copy took about 0.21 ms. The [CPU submission measurements](rate-090-presentation.csv) show median preparation of 2 µs and a 3.5–3.9 ms median delay from recording to preparation. Testing how much rendering is queued ahead of the phone texture is a higher priority than further tuning copy throughput. A GPU timestamp at submission cannot measure how long the completed game frame waits for display.

**Limits.** The primary windows were sequential and each condition ran once. REDMAGIC's median replay-to-encoder time on PengVIn shifted from 52 to 41 ms, before encoding even started. On Vodka, Fold7's median frame age rose 7.6 ms despite smaller bursts and a similar GPU wait. The tests support smaller keyframes and lower bandwidth across both games. They do not establish a consistent end-to-end latency improvement. On PengVIn with Fold7, 851 fixed and 797 tuned observations failed the marker contrast threshold. The retained samples may be biased. Minimum available RAM across the suite was 11,843 MiB. Swapping continued. No visual quality, battery or touch measurements were taken. Coarser keyframe quantization can reduce detail.

## Evidence

The [analysis instructions](../scripts/benchmark/README.md#adaptive-avc-and-queue-diagnostics) cover the numeric evidence. Trial names use `pg` for PengVIn, `vod` for Vodka, `f` for Fold7 and `r` for REDMAGIC. The `adaptive` rows are the discarded pilot. The `tuned` rows use the final policy. Only the lab builds included timestamp extraction, extra logging and GPU probes.

- [Frame age, desktop timing and bandwidth](rate-090-wifi.csv), [encoder rates and bursts](rate-090-rates.csv), [capture](rate-090-capture.csv) and [worker scheduling](rate-090-schedule.csv)
- [SurfaceFlinger](rate-090-sf.csv), [Vodka GPU](rate-090-gpu.csv) and [CPU submission](rate-090-presentation.csv)
- [Receiver and memory pressure](rate-090-receiver.csv), [stall events](rate-090-events.csv) and [refresh incidents](rate-090-refresh.csv)
