# Android tile performance with a shorter Vodka queue · build 44

**Keep Vodka’s usual presentation settings.** Across four launches, requesting a one-frame limit at the runner increased median PC delay by 2.8 ms on Fold7 and 4.0 ms on REDMAGIC. An [earlier experiment](swapchain.md) favored that limit. The direction changed between experiments, and the slowest launch in this series accounted for most of the difference. The [one-session option](swapchain.md#trying-the-runner-limit-on-linux) remains available for local testing.

[Individual trials](queue-44.csv) · [Launch order](queue-44.plan.csv) · [Group results](queue-44.groups.csv) · [Frame-time readouts](queue-44.hud.csv) · [Relative timing traces](queue-44.json.gz) · [Reproduce the tables](../scripts/benchmark/README.md#repeated-presentation-trials)

## What reached the game

Each row covers two separate shares. Each pair of figures gives the median and 95th percentile in milliseconds. We averaged the two per-share results within each row. **Frame age** starts at the replay drawing the picture on the phone. **PC delay** starts when the relay finishes assembling it. Both end with a matched desktop sample. Frame age includes repeats. PC delay uses the first observation of each uniquely matched picture, on one clock. **Game** gives the median of each run's frame-time readouts, averaged across the two runs. **Rate** is H.264 payload in Mbit/s.

| Game and queue | Phone | Frame age | PC delay | Game (ms) | Rate |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 88.7 / 115.6 | 52.0 / 72.6 | 19.7 | 1.72 |
| PengVIn | REDMAGIC | 115.5 / 148.5 | 52.8 / 77.3 | 20.9 | 1.70 |
| Vodka reference | Fold7 | 105.8 / 133.8 | 66.3 / 85.4 | 24.5 | 1.73 |
| Vodka reference | REDMAGIC | 128.8 / 164.3 | 65.6 / 87.5 | 24.1 | 1.69 |
| Vodka one frame | Fold7 | 105.1 / 134.4 | 69.2 / 89.0 | 25.9 | 1.73 |
| Vodka one frame | REDMAGIC | 131.2 / 167.4 | 69.7 / 95.7 | 26.1 | 1.69 |

The 12 complete UDP windows accounted for 192 steady seconds. The game accepted 5,020 of 5,020 transmitted pictures including picture 1 on every share. We matched 7,899 of 7,940 steady desktop samples and identified 4,144 first observations. No matched steady sample exceeded 250 ms. We also recorded a separate fallback, detailed below, and two incomplete attempts. There were 15 attempts in total.

The first one-frame launch had median PC delays of 71.9 ms on Fold7 and 73.1 ms on REDMAGIC. The last had 66.5 and 66.3 ms. The two reference launches ranged from 64.0 to 67.3 ms across both phones. The lower game frame times in the middle launches followed the same pattern. With two launches per setting, we cannot separate normal variation from a change in the queue itself.

REDMAGIC’s frame age exceeded Fold7’s by 23–27 ms in all three groups. The PC delays differed by less than 1 ms between phones within each group. The difference warrants further measurement on the phone and network. The shortest clock-probe round trip in each window ranged from 22.3 to 35.1 ms, so small cross-device differences are uncertain. Time from the last still reply to the first matched video picture averaged 276 ms on PengVIn and 304 ms on reference Vodka for REDMAGIC, versus 192 and 187 ms for Fold7. The [startup study](startup.md) explains why first acceptance and first observation can differ.

## REDMAGIC switched to TCP during one additional share

The [build 45 comparison](fallback-45.md) measures the subsequent recovery change with a controlled interruption.

During the third measured Vodka launch, the relay took 123 ms between assembling UDP pictures 82 and 83. Pictures 83 and 84 then arrived less than a millisecond apart. The game accepted both. Their encoded sizes were 67,165 and 38,036 bytes. The sender began sending picture 85 (29,336 bytes) but did not record completion. There is no corresponding relay assembly. The last acknowledgment read on the phone before the switch was for 82. These events locate the interruption inside the send. They cannot distinguish socket backpressure from another local error. The trace does not contain the exception.

The relay acknowledged one still 39.9 ms after the last accepted UDP picture, followed by the first H.264 picture over TLS about 197.1 ms later. The game view showed the still's stamp on seven consecutive samples. The first match for the next picture came **207.3 ms** after the first match for the still. The two capture half-intervals were 15.5 and 8.0 ms. This recovery left a visible pause.

The [event excerpt](queue-44-fallback.csv) retains relative phone and desktop times. Phone time starts at the first instrumentation event. Desktop time starts at the first acknowledged still of the share. Compare durations within the same clock. The input column counts encoder inputs from one. The still reuses the stamp of input 85. The relay reports reply events after receiving the game's response. In the excerpt, an expanded 2,097,152-byte image identifies the still, and subsequent smaller video payloads use the reliable path.

We kept the mixed-transport run separate because the startup analyzer expects one encoder session. A fresh share on the same game process provided the replacement window. Successful UDP windows alone overstate continuity.

## Test conditions and exclusions

- We launched isolated copies of PengVIn 0.3.3 and stock Vodka under Proton Experimental. Their executable SHA-256 values were `ec01895e575d5a5e7319b9360fdb6142398cb2254beaef89c0a8cb18f9e28faf` and `15df4824b8451fc75212da390316c91529d7ffc4aea17f96cdf0367e9f4b7ccb`. We used the build 44 packaged plugins from `294bcdc`, a separate timing preview and relay built from that commit, and a private 1920 × 1080 desktop. The normal signed APK has no probes.
- Both phones played the same [25 fps Parkrun camera recording](camera-latency.md) in a dedicated Android app. We shared just that app using GPU projection, hardware H.264 and automatic transport. These are in-game measurements of prerecorded motion. Live camera sensor delay, physical touch, display scanout, battery drain and the cost against an idle game were outside this test.
- Both phones and the PC used router Wi-Fi. We checked both routes, an established phone connection and empty ADB forwarding and reverse lists during each window. REDMAGIC used USB debugging. Fold7 used wireless debugging on the cover screen. Recording used a RAM filesystem with the local model service paused.
- PengVIn used a single launch with four shares. Vodka used four fresh measured launches, with runner limits 1, 0, 0, 1. Phone order reversed on successive launches. We checked the requested settings in each process. The Proton log confirmed two buffers at 3840 × 2160 and a latency setting of three frames for that game surface. The live number of outstanding presents is unknown. One preliminary boot lacked Proton graphics logging and contributed no shares.
- Each share used a roughly 23-second capture. The analysis keeps complete picture sequences through second 17 from the first acknowledged still. Steady measurements span seconds 1 through 17. The timestamp reader used a leader tolerance of 5, a contrast threshold of 25 and a minimum coverage of 90% throughout. The shortest of six clock probes estimates the phone offset. [Measurement details](startup.md) explain matching and phone clock uncertainty.
- Several initial stills carried an earlier replay stamp while the player resumed. Two initial blank stamps in `pg-redmagic-v1` are encoded as −1,000,000 in the shared data to avoid disclosing absolute phone uptime. Unmatched samples are null. The reported results are identical before and after this substitution. The startup comparison uses the last still reply, including when the last still cannot be matched visually.
- We replaced two incomplete Fold7 attempts. PengVIn lost the phone connection before the first video trace and went into an idle camera view. A Vodka desktop capture terminated mid-run. Neither supplies a complete measurement. The plan records the accepted IDs in execution order, including replacement IDs. We stopped sharing and restarted each time.
- On Vodka the first attempt to open the phone sometimes failed after the hook was active, even after waiting 24 seconds. We checked visibility before retrying. This happened before timing began. The earlier [game-thread study](swapchain.md#loading-and-game-thread-gaps) also found loading gaps while native frames continued. These observations cannot establish a shared cause. The frame-time readouts here are sparse samples and can miss individual hitches.
