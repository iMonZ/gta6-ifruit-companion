# Android capture, Wi-Fi and Vodka draw pacing

## Implementation

**Projection.** The Android projection worker now allows callbacks up to 2 ms early on a 33 ms motion cadence, down from 8 ms. It carries the borrowed time into the next deadline. The polling timer uses the same lower bound. This limits bursts when SurfaceFlinger delivers several changes close together. It does not change display settings or control other Android applications.

**Replay.** The optional camera test player schedules its next invalidation at the next 40 ms footage boundary. Previously it submitted duplicate images at the display refresh rate. Both sides of the comparison use the same revised player. The [previous camera study](rate-video.md) used a different player cadence and its figures are historical context only.

**Packets.** When an H.264 picture exceeds eight UDP fragments, the sender aims to send groups of four at intervals of 600 µs. It counts time spent encrypting, writing or waiting for the scheduler. A naturally slower sender does not sleep. The final pacing deadline is 4.8 ms after starting the picture. The OS can overshoot this target. Smaller pictures and feedback remain unpaced.

**TLS heartbeat.** While sharing over UDP, the previous sender waited for a TLS response every four seconds before sending the next picture. A new worker handles one outstanding heartbeat while UDP video continues. The next TLS operation waits for its result. The projection worker checks completion, failure and timeout during motion. Closing the connection cancels socket I/O. The phone still requests decoder refreshes and switches to reliable delivery using the existing feedback policy.

**Vodka.** The game now checks for recorded and submitted phone texture uploads before queuing another private draw. It counts the current owner's pending command lists and submissions with incomplete fences. At two outstanding uploads it coalesces another draw, keeping the persistent texture and checking again on the next script tick. An unchanged revision also enters this mode after 120 ms. An 80 ms refresh prevents an abandoned command list from suppressing draws indefinitely. The limit is a scheduling target for private uploads. It does not cap the game's swapchain or delay the game thread waiting on a GPU fence. The render thread still selects the newest picture just before submission. Revocation and the neutral underlay remain active.

## In-game setup

We ran two controls and two final trials on each combination of game and handset. Each timed interval lasted 60 seconds. Two additional PengVIn pilots tested the pacing changes before moving the heartbeat off the capture thread. These pilots are retained separately. During the REDMAGIC pilot, four packet arrival gaps started around seconds 37, 41, 45 and 49. The largest gap was 361 ms. Corresponding gaps were already present between phone writes. The desktop also measured high router RTT during this period. The four-second alignment implicated the synchronous heartbeat, but the pilot did not directly time that call.

Both games used private 1920 × 1080 sessions, frame generation off and [25 fps Parkrun camera replay](camera-latency.md). Both phones used hardware H.264, GPU projection and [adaptive bitrate](rate-video.md). The desktop stayed online through its existing Wi-Fi router. For each trial we checked the WLAN route, the phone's established relay connection and empty ADB forward and reverse lists. REDMAGIC instrumentation used USB. Fold7 buffered its logs locally during the timed interval and returned them over wireless ADB. Recording used RAM and the local model was paused.

The control used the behavior at `bc2dcca` with the revised player. The instrumented preview isolated the new settings from installed apps. A lab-only Vodka plugin logged queue decisions, including what it would have deferred during controls. No trial toggles or per-frame diagnostics ship in the release.

PengVIn used an isolated fullscreen desktop. Its shifted frame-time HUD left six rows of each digit in the original crop. We [matched them independently](../scripts/benchmark/README.md#frame-and-packet-pacing) against complete reference captures. This recovered 741 readings across ten windows. The replay strip is a separate measurement. The 252 JPEG assets match the earlier camera package. The player also uses the current camera label.

Vodka's first Fold7 control had large submission gaps during its first 20 seconds. We retained the complete minute in the primary analysis and checked the final 40 seconds separately across all eight Vodka windows. This follow-up analysis was chosen after observing the first control.

## Results

Each row shows both one-minute repeats in chronological order. Frame age runs from the draw timestamp in the player to a matching desktop observation, including repeated observations. The pooled columns combine both windows for that row. All times are in milliseconds. These are screen samples, without touch or physical scanout measurements.

| Game | Phone | Policy | Run medians | Run p95s | Pooled median / p95 / max | Desktop medians | Mbit/s |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | base | 80.1 / 78.3 | 104.1 / 101.9 | 79.2 / 103.0 / 131.0 | 14.3 / 14.0 | 1.798 / 1.786 |
| PengVIn | Fold7 | paced | 81.4 / 77.7 | 104.8 / 102.0 | 79.5 / 103.8 / 169.3 | 14.3 / 14.7 | 1.797 / 1.792 |
| PengVIn | REDMAGIC | base | 109.8 / 105.7 | 144.4 / 138.7 | 107.7 / 141.4 / 197.4 | 13.9 / 14.8 | 1.728 / 1.727 |
| PengVIn | REDMAGIC | paced | 108.9 / 102.3 | 141.9 / 134.4 | 105.9 / 138.6 / 393.9 | 14.7 / 14.7 | 1.603 / 1.726 |
| Vodka | Fold7 | base | 115.6 / 112.0 | 278.8 / 158.1 | 113.7 / 224.5 / 621.1 | 26.3 / 26.9 | 1.726 / 1.807 |
| Vodka | Fold7 | paced | 111.0 / 111.3 | 140.9 / 139.2 | 111.2 / 140.1 / 160.0 | 25.8 / 25.9 | 1.796 / 1.757 |
| Vodka | REDMAGIC | base | 135.1 / 137.5 | 172.1 / 173.8 | 136.7 / 173.2 / 221.3 | 25.8 / 26.0 | 1.722 / 1.715 |
| Vodka | REDMAGIC | paced | 141.0 / 135.7 | 188.1 / 169.4 | 138.0 / 178.2 / 291.0 | 26.1 / 26.4 | 1.721 / 1.725 |

### Capture and delivery

Counts cover both runs. The first two columns after the policy count changed GPU pictures less than 30 ms and more than 55 ms apart. Paced pictures had at least one requested pause. Packet density gives each run’s p95 of the peak fragment count in 250 µs for complete pictures larger than eight fragments. Arrival gaps exceed 100 ms. The sender logs include about five extra seconds per window.

| Game | Phone | Policy | Short | Long | Paced pictures | Packet density | Arrival gaps | Observations over 250 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | base | 40 | 0 | 0 | 27.0 / 27.0 | 0 | 0 |
| PengVIn | Fold7 | paced | 0 | 0 | 562 | 20.0 / 20.0 | 0 | 0 |
| PengVIn | REDMAGIC | base | 198 | 60 | 0 | 12.0 / 12.0 | 1 | 0 |
| PengVIn | REDMAGIC | paced | 2 | 32 | 0 | 12.0 / 13.0 | 1 | 7 |
| Vodka | Fold7 | base | 30 | 1 | 0 | 27.0 / 27.0 | 0 | 191 |
| Vodka | Fold7 | paced | 0 | 0 | 527 | 21.2 / 20.0 | 0 | 0 |
| Vodka | REDMAGIC | base | 385 | 105 | 0 | 12.0 / 14.3 | 1 | 0 |
| Vodka | REDMAGIC | paced | 3 | 36 | 2 | 13.0 / 13.0 | 0 | 12 |

### Vodka

GPU measurements use the same [clock calibration and texture timestamps](rate-video.md#vodka-gpu-timing) as the previous study. The depth counts only the phone uploads at the script decision point. Submission to copy includes earlier game commands, driver work and queueing. It excludes presentation after the copy.

| Phone | Policy | Decisions | Depth ≥2 | Deferred | GPU samples | Submit to copy medians (ms) | Barriers and copy medians (µs) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | base | 4041 | 0 | 0 | 506 | 13.93 / 17.89 | 216.2 / 211.9 |
| Fold7 | paced | 4610 | 0 | 0 | 577 | 15.92 / 18.35 | 215.3 / 208.1 |
| REDMAGIC | base | 4610 | 0 | 0 | 578 | 16.88 / 17.90 | 213.5 / 208.2 |
| REDMAGIC | paced | 4376 | 0 | 1 | 549 | 15.34 / 18.47 | 217.6 / 211.3 |

## What changed

**REDMAGIC capture.** Across both games, intervals below 30 ms fell from 583 to 5 and intervals above 55 ms fell from 165 to 68. Each 12-second FrameTimeline sample contained 298–299 replay frames. The primary median delay from app completion to SurfaceFlinger start was 10.4–11.2 ms across runs. The previous player produced about 720 app frames per trace with a roughly 26 ms delay. Both current conditions benefit from the player change. The improvement over that older study cannot be assigned to the companion.

**Wi-Fi delivery.** On Fold7, the p95 burst density fell from 27 fragments to 20–21.2. The phone spent more time writing each large keyframe. REDMAGIC's natural write time usually exceeded the pacing deadlines, with only two pictures needing a pause across its four paced runs. There were 120 timed asynchronous heartbeats. The slowest took 27.79 ms, so these windows did not reproduce the same multi-hundred-millisecond heartbeat delays suspected during the pilot. The controlled slow-write test verifies that the capture thread can keep working while the TLS writer is blocked.

A paced REDMAGIC run on PengVIn still reached 394 ms frame age. During a 117 ms arrival gap, the phone wrote two pictures inside the gap. One decoder refresh incident took 185 ms from the first refresh reply to the next accepted picture. On Vodka, REDMAGIC's pooled p95 increased from 173.2 to 178.2 ms. More regular capture does not guarantee smoother display.

**Vodka queue.** Across 17,637 script decisions during motion, no sample had two outstanding phone uploads. Only one draw was deferred, due to inactivity. The private upload limit did not constrain the game queue. On the static setup screen before streaming, the enabled scheduler deferred 346 of 467 draw requests. The separate numeric trace `setup-admission.txt` ends at the first change from setup revision 1. This is a reduction in redundant draws. It does not measure power consumption or a speedup in the main game.

Vodka's first Fold7 control reached 621 ms frame age and had a 365 ms gap between texture submissions. The second reached 420 ms and had a 230 ms submission gap. The two paced runs had submission gaps no larger than 37 ms. Neither control had a packet arrival gap over 100 ms. For the last 40 seconds of each run, the Fold7 control p95s were 139.8 and 183.1 ms versus 140.2 and 137.9 ms paced. The corresponding REDMAGIC values were 174.5 and 172.5 ms versus 173.5 and 170.8 ms. Large game stalls dominate the Fold7 comparison. The scheduling counters provide no evidence that limiting private upload depth prevented these stalls.

**Limits.** The windows ran sequentially in one session per port with two repeats per setting. The local model was paused, but background compilation and swapping continued. Minimum available memory fell to 4,771 MiB during the first paced REDMAGIC Vodka window. Matched replay coverage ranged from 99.6% to 100%. Clock alignment uses the shortest of six probes and capture midpoints. Small differences in frame age are within measurement uncertainty. This study does not isolate the individual contribution of every change or establish an overall latency improvement.

## Evidence

The [analysis tools](../scripts/benchmark/README.md#frame-and-packet-pacing) use numeric extracts. In the tables, `pg` and `vod` identify the ports. The suffixes `f` and `r` identify Fold7 and REDMAGIC. Both ports use `base1` and `base2` as controls. The PengVIn `paced1` windows are pilots, with `paced2` and `paced3` the final runs. Vodka uses `paced1` and `paced2` for the final runs. The upgraded preview was re-paired before the first final paced window. Early pairing and picker retries did not record timed trials.

- [Frame age, desktop timing and traffic](pace-090-wifi.csv), [pacing and queue counters](pace-090-pacing.csv), [AVC rates](pace-090-rates.csv)
- [SurfaceFlinger](pace-090-sf.csv), [capture stages](pace-090-capture.csv), [worker scheduling](pace-090-schedule.csv)
- [GPU probes](pace-090-gpu.csv), [submission timing](pace-090-presentation.csv)
- [Receiver and pressure](pace-090-receiver.csv), [stall events](pace-090-events.csv), [refresh incidents](pace-090-refresh.csv)
