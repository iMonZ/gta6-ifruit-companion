# Vodka presentation, game stalls and REDMAGIC recovery

The [follow-up comparison](swapchain.md) changes each presentation setting independently and records callback gaps during loading separately from gameplay.

## Changes

**Android.** [ShareDatagram](../android/src/com/gta6/ifruit/ShareDatagram.java) can probe for a clean picture after two outstanding pictures and 80 ms of silence. If the relay still needs a refresh for a later picture, the first retry can advance to 30 ms after the request. Subsequent retries retain the backoff. The test checks sequence order, silence, reset and persistent failure. This policy runs on both phones.

**Vodka.** [The reference launcher](../vodka/launch/Play-Vodka.sh) accepts `--stock --one-present`. The profile asks the runner to limit unfinished asynchronous presents to one and [vkd3d-proton](https://github.com/HansKristian-Work/vkd3d-proton/blob/master/libs/vkd3d/swapchain.c) to use two frames for internal latency. Omit the option to restore the original behavior. The [process environment and Proton logs](flight-090-profiles.csv) confirmed the requested runner limit and the swapchain setting in each session. The release runner suppressed the outstanding-present debug counter. Both cases used a two-buffer 3840 × 2160 swapchain with 1920 × 1080 desktop observations. We tested the equivalent environment on the private Proton launch and separately exercised the reference wrapper with a test launcher.

## Method

We ran private gameplay sessions in the truck scene, frame generation off. The Android tile received [25 fps moving Parkrun footage](camera-latency.md) through GPU projection, hardware H.264 and the adaptive transport. Both phones used the normal Wi-Fi router. Each trial checked the WLAN route, the phone connection to the relay and empty ADB forward and reverse lists. REDMAGIC used USB instrumentation. Fold7 used wireless ADB with buffered phone logs. The desktop recorder used RAM with the local model paused. We used a separate preview application and instrumented plugins. These measurements exclude physical scanout, touch response, power and live handset camera capture.

The controls retained the pacing, adaptive bitrate, direct uploads and heartbeat behavior from `26e5c03`. Only the recovery policy changed on PengVIn. Vodka also changed both presentation settings together on a fresh launch. We cannot isolate the contribution of each switch. Each 45-second window required fresh sharing consent. Both phones ran twice per condition. Four more windows tested deliberate loss on REDMAGIC. Four additional Vodka controls followed the change in CPU load.

## Deliberate REDMAGIC losses

In each loss window the preview omitted picture 150 and every 120th picture thereafter through 1110, plus the next keyframe after each omission. The relay trace confirms the omitted sequences were absent. These are deliberate sender omissions on a real Wi-Fi stream. They do not estimate the probability of radio loss. Each row contains nine pairs. All 36 incidents recovered. The figures measure the relay's acceptance of a decodable picture and include normal picture spacing. The last column starts at the first negative reply.

| Game | Recovery | Median gap (ms) | Longest gap (ms) | Median negative to acceptance (ms) |
| --- | --- | ---: | ---: | ---: |
| PengVIn | Control | 243 | 274 | 171 |
| PengVIn | Candidate | 205 | 265 | 128 |
| Vodka | Control | 242 | 273 | 169 |
| Vodka | Candidate | 213 | 275 | 154 |

Median acceptance gaps were shorter on both games. The longest Vodka gap grew by 2 ms. With one loss window per policy per game, these measurements support keeping the bounded retry and continuing to monitor tail latency. [Per-incident data](flight-090-loss.csv) and [decoder replies](flight-090-refresh.csv) are separate from the ordinary runs.

## Ordinary motion results

Frame age runs from the replay draw timestamp to a matched desktop observation. Each pair of runs is shown in order. The pooled median and p95 weight individual samples, including repeats. A slower game can contribute fewer samples. Times are milliseconds. The desktop column uses the HUD, and the GPU wait column measures submission to the texture copy. CPU pressure is the percentage of sampled time with runnable work waiting for CPU across the system.

| Game | Phone | Policy | Run medians | Run p95s | Pooled median / p95 | Desktop medians | GPU wait medians | CPU pressure % |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | base | 79.8 / 74.4 | 105.8 / 99.9 | 77.3 / 103.5 | 16.9 / 16.4 | — | 0.6 / 0.6 |
| PengVIn | Fold7 | fast | 81.1 / 82.3 | 106.2 / 107.7 | 81.8 / 107.1 | 16.2 / 16.2 | — | 0.6 / 0.6 |
| PengVIn | REDMAGIC | base | 113.7 / 113.6 | 144.9 / 146.2 | 113.7 / 145.8 | 15.2 / 16.1 | — | 0.6 / 0.6 |
| PengVIn | REDMAGIC | fast | 115.4 / 116.2 | 148.6 / 148.4 | 115.7 / 148.5 | 15.7 / 16.2 | — | 0.9 / 0.6 |
| Vodka | Fold7 | base | 111.8 / 118.2 | 141.5 / 146.5 | 114.9 / 144.2 | 26.4 / 31.0 | 18.4 / 20.5 | 4.8 / 5.9 |
| Vodka | Fold7 | fast | 190.0 / 192.5 | 260.5 / 266.2 | 191.4 / 262.7 | 80.1 / 84.8 | 7.0 / 8.7 | 21.4 / 23.8 |
| Vodka | Fold7 | repeat | 164.4 / 170.5 | 229.0 / 227.2 | 167.5 / 228.3 | 71.8 / 70.6 | 5.7 / 6.7 | 19.4 / 19.1 |
| Vodka | REDMAGIC | base | 142.5 / 146.1 | 178.3 / 180.3 | 144.4 / 179.4 | 27.2 / 30.1 | 19.5 / 21.4 | 4.1 / 4.7 |
| Vodka | REDMAGIC | fast | 163.6 / 225.0 | 264.4 / 289.0 | 193.4 / 279.2 | 46.2 / 78.1 | 12.6 / 7.8 | 12.8 / 21.3 |
| Vodka | REDMAGIC | repeat | 198.4 / 198.7 | 260.4 / 258.0 | 198.6 / 259.0 | 69.5 / 69.6 | 6.7 / 6.5 | 19.4 / 19.1 |

**Reading the table.** `base` denotes the original control, `fast` the candidate, and `repeat` the extra control runs under background load. The candidate name is a trial identifier. The ordinary PengVIn windows alternate settings and reverse order in the second round. Vodka ran controls first, then the candidate, then repeated controls. Both limits are startup settings. Each launch used a private copy of the same cache.

All 24 windows used encrypted UDP. We matched 38,771 of 39,429 samples, with at least 92.66% coverage per window. A timestamp must have enough contrast and match a real input stamp. REDMAGIC on PengVIn lost more matches, including high-contrast symbols with no corresponding input. Lowest clock probe round trips per trial ranged from 22.37 to 47.40 ms. We use the shortest probe's midpoint to align clocks. Directional asymmetry is unknown. Differences of a few milliseconds are inconclusive. The [ordinary streams and loss windows](flight-090-wifi.csv) include bandwidth and coverage.

## Game-thread investigation

**Load change.** Other CPU-intensive video processing started about 23 seconds into `vod-fast1-r-auto`. Contention already varied before the change. [Five-second intervals](flight-090-contention.csv) show CPU pressure of 2.9–5.5% over the first 15 seconds and 21.3–23.1% from 25 seconds onward. Median game intervals rose from 30.7–33.3 to 79.3–88.4 ms. Frame age rose from 143–156 to 213–233 ms. We retained the entire run. The repeat controls had substantial but different CPU pressure. The experiment did not randomize or isolate the background work.

**During streaming.** In the four ordinary candidate windows, 1,877 of 1,901 callback gaps above 50 ms overlapped a long native frame for at least half the gap. A complete UDP picture arrived in 1,895 of those gaps. The longest measured callback body was 29.4 ms, and the longest Present call was 5.6 ms. In the four loaded controls, 2,401 of 2,452 gaps overlapped long frames. Their longest callback body was 9.7 ms and longest Present call 2.7 ms. In the original controls only three gaps exceeded 50 ms. This points to delays between callbacks under contention. The traces do not isolate a particular thread or lock. They cannot rule out other plugin or scheduling costs. Native timing fields can overlap.

**During loading.** The [first 45 seconds of callbacks](flight-090-startup.csv) from each initial launch contain 10 gaps over 50 ms on the control and 24 on the candidate. The two longest logged frames were 237.6 ms and 263.0 ms, respectively, including 222.5 ms and 210.2 ms of preparation. Two different candidate frames spent 205.5 and 187.1 ms in Present. The longest control callback gap, 814.9 ms, lacked a matching host frame. The initial setup also encountered two untimed startup stalls while configuring file logging. The measured launches redirected the console to RAM.

**Decision.** Keep the bounded Android recovery change. Leave Vodka's presentation profile off by default. A shorter GPU wait also occurred under load with the original settings. The comparison does not establish a frame-age improvement from either queue setting. The next comparison should hold CPU demand constant, vary the two limits independently and use a runner exposing the outstanding-present counter.

### Evidence

- [Collection and reproduction](../scripts/benchmark/README.md#presentation-and-recovery), [callback and host intervals](flight-090-stalls.csv), [GPU timestamps](flight-090-gpu.csv) and [texture submissions](flight-090-presentation.csv)
- [Receiver pressure](flight-090-receiver.csv), [individual stalls](flight-090-events.csv), [packet and display pacing](flight-090-pacing.csv) and [bitrate](flight-090-rates.csv)
- [Capture](flight-090-capture.csv), [capture scheduling](flight-090-schedule.csv) and [REDMAGIC SurfaceFlinger](flight-090-sf.csv)
