# H.264 startup in the Android tile · build 40

**Keep the build 40 startup change.** REDMAGIC needed a refresh at the beginning of all six control shares. All six shares using the new policy delivered picture 1. The median time from the last JPEG reply to the first matched video picture fell from 304 to 244 ms on PengVIn and from 306 to 269 ms on Vodka. The results support more reliable startup. They do not show a consistent reduction in steady frame age.

The difference varied with setup time. The first REDMAGIC Vodka run with the new policy took 158 ms to prepare and first matched video after 322 ms, slower than its control at 306 ms. On the next pair, preparation took 89 and 87 ms and the first matches came at 320 and 269 ms. Skipping the old picture cannot recover the time already spent opening the encoder and transport.

The Fold7 setup time never reached the 66 ms threshold during the six build 40 shares. The two conditions therefore executed the same startup path on those shares. One Vodka control took 74 ms to prepare and needed two refreshes. These data cannot establish a benefit from deferral on Fold7.

[All 24 runs](startup-40.csv) · [Relative timing traces](startup-40.json.gz) · [Frame-time readouts](startup-40-hud.csv) · [Reproduction and probes](../scripts/benchmark/README.md#in-game-h264-startup)

## What changed

The [earlier receiver test](feedback.md) showed REDMAGIC sometimes holding the picture that triggered motion while it opened the encoder and negotiated the encrypted video path. By the time it sent that first keyframe the picture was already old. Build 40 keeps the prepared encoder but skips that picture if preparation has taken at least 66 ms. This leaves the worker free to collect a fresher picture. The freshness limit, bitrate policy, fallback and dependency checks are identical in the two conditions.

## How to read the results

- **First accepted** is the sequence at which the relay first sent a 204 reply. For video this follows the [game receiver](../pengvin/ifruit-companion/src/reverse.rs) accepting the picture. A 205 requests a refresh. Seeing a 205 alone does not identify its cause.
- **Reply gap** starts at the final JPEG response from the game. It ends at the first video acceptance. It includes preparation, encoding, transport and game processing.
- **First match** starts at the same JPEG response and ends at the first matched desktop sample of an accepted video picture. This is an upper estimate of the wait to observe video. The recorder can skip a displayed picture, or fail to read its timestamp.
- **Visible gap** in the CSV uses two desktop observations, the first match of the last JPEG and the first match of video. It is blank if the final JPEG has no unambiguous match. A repeated stamp across the video boundary cannot tell us which codec produced the visible picture.
- **Steady frame age** uses the replay draw stamp and the midpoint of each matching capture from seconds 1 through 17, including repeats. The shortest of six clock probes estimates the phone offset. ADB uptime resolution, path asymmetry and sampling error limit precision. For a desktop-only check, **assembly to observation** uses the first matching sample per picture and the time the PC assembled its last fragment.

## Startup measurements

Each cell lists the three trials in order within that condition. Times are in milliseconds. Control and build 40 shared one install. The only switch was whether to skip the old picture after a long setup. An asterisk flags low coverage.

| Game and handset | Condition | Setup | First accepted sequence | Reply gap | First match |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn REDMAGIC | Control | 168 / 85 / 103 | 3 / 2 / 3 | 334 / 203 / 261 | 395 / 240 / 304 |
| PengVIn REDMAGIC | Build 40 | 93 / 94 / 107 | 1 / 1 / 1 | 192 / 194 / 189 | 235 / 277 / 244 |
| PengVIn Fold7 | Control | 48 / 42 / 50 | 1 / 1 / 1 | 105 / 92 / 103 | 955\* / 153\* / 137 |
| PengVIn Fold7 | Build 40 | 65 / 51 / 43 | 1 / 1 / 1 | 119 / 97 / 87 | 160\* / 145 / 128 |
| Vodka REDMAGIC | Control | 80 / 89 / 88 | 3 / 3 / 2 | 223 / 239 / 193 | 306 / 320 / 281 |
| Vodka REDMAGIC | Build 40 | 158 / 87 / 90 | 1 / 1 / 1 | 259 / 187 / 174 | 322 / 269 / 266 |
| Vodka Fold7 | Control | 74 / 48 / 50 | 3 / 1 / 1 | 178 / 100 / 93 | 337 / 163 / 167 |
| Vodka Fold7 | Build 40 | 41 / 49 / 44 | 1 / 1 / 1 | 85 / 99 / 97 | 135 / 154 / 159 |

## Steady motion

These are medians of individual run statistics, giving each qualifying run equal weight. Columns show milliseconds. Comparisons with only one qualifying run are particularly weak.

| Game and handset | Condition | Runs | Age median | Age p95 | Assembly to observation median | Assembly to observation p95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn REDMAGIC | Control | 3 | 119.9 | 153.8 | 52.5 | 74.7 |
| PengVIn REDMAGIC | Build 40 | 3 | 115.8 | 149.2 | 53.0 | 74.7 |
| PengVIn Fold7 | Control | 1 | 95.8 | 125.3 | 54.0 | 77.2 |
| PengVIn Fold7 | Build 40 | 2 | 92.3 | 120.2 | 54.2 | 76.4 |
| Vodka REDMAGIC | Control | 3 | 125.6 | 162.4 | 65.0 | 93.4 |
| Vodka REDMAGIC | Build 40 | 3 | 125.8 | 159.9 | 64.6 | 86.4 |
| Vodka Fold7 | Control | 3 | 107.5 | 139.0 | 64.7 | 85.5 |
| Vodka Fold7 | Build 40 | 3 | 100.3 | 129.0 | 67.2 | 87.5 |

Across the 24 windows the trace matched 10,046 sends to replies. There were 10,034 acceptances and 12 refresh requests, all refreshes in the control runs. In the 21 windows meeting the coverage threshold, 14,429 of 14,617 steady samples matched. No matched steady sample in those windows was older than 250 ms. The shortest clock round trip per run ranged from 22.0 to 37.2 ms. Small cross-device timing differences are uncertain.

The game's sampled frame-time readout had a median of 21.5 ms on PengVIn and 24.2 ms on Vodka. We sampled about every 0.8 seconds. We read 237 of 237 Vodka title samples and accepted 205 of 237 PengVIn HUD samples. For PengVIn we matched five digit glyphs to templates, requiring a mean error below 6 per glyph, a margin over 24 against the next template and an FPS × milliseconds product within 50 of 1,000. Blank entries are unreadable. These are coarse readouts during sharing. There was no sharing-off baseline or per-frame CPU/GPU trace in this comparison.

## Test conditions

Each runner used one private game process with the packaged Linux PengVIn plugin or the stock Vodka VISE plugin from the local build 40 set. Both ran with frame generation off. PengVIn was on foot near a storefront. Vodka was parked in the truck, using Proton Experimental, a single queue and default presentation limits. Compare settings **within** each game. Different scenes and game processes prevent a controlled performance ranking across games.

There were three shares per condition per phone in each game. For PengVIn, A was REDMAGIC and B was Fold7. For Vodka, A was Fold7 and B was REDMAGIC. Each game ran the following sequence.

| Block | First | Second | Third | Fourth |
| --- | --- | --- | --- | --- |
| 1 | A control | B build 40 | A build 40 | B control |
| 2 | B control | A build 40 | B build 40 | A control |
| 3 | B build 40 | A control | B control | A build 40 |

The third block followed a sampling issue in the first two blocks on PengVIn. Repeated shares within one process cannot estimate variation between launches.

A separate preview of the build 40 Android code read the setting at the start of each share. Control kept the initiating picture. The other condition used the shipping logic. Both conditions used the same instrumented APK and relay. For each run we selected only the [moving 25 fps Parkrun replay](camera-latency.md) in Android's screen chooser with Auto and hardware AVC enabled. We checked that the Android tile was open. A moving clip played on both phones and appeared on the private desktop. It was prerecorded footage. This test does not measure a live handset camera sensor, panel scanout, physical touch or battery drain.

The PC and both handsets used the router WLAN. Each share checked the routes on both ends, the established phone connection and empty ADB forwarding lists. REDMAGIC used USB instrumentation. Fold7 used wireless ADB. Phone events stayed in memory until the end of each share. The desktop recorder wrote to RAM. The local memory model was paused for gameplay.

## Measurement checks

The recorder read the 32-bit stamp at encoder input and matched it to the same stamp in a desktop crop. It checks picture lengths across the phone and relay, requires a unique input stamp, excludes observations before packet assembly and requires contrast of at least 25. Sequence numbers alone cannot identify what the desktop showed.

One PengVIn warm-up showed video but lacked relay events because the build used a symlinked path that missed the instrumentation overlay. We verified the rebuilt relay emitted events and excluded the warm-up. The first REDMAGIC share in Vodka resumed from the system app chooser after a shell interruption. Capture had not started. The measured run includes the first still and the full transition.

On Fold7 the clock moved vertically as the character moved the in-game phone. In dim light the original reader included some of the background when locating the black leader. In the first PengVIn Fold7 control the first reliable read was picture 23, almost a second after the last still response. That result cannot establish a one-second freeze.

We narrowed the brightness tolerance for locating the leader from 26 to 5. The 25-level contrast check for reading the bits stayed the same. We could re-read the first 260 samples of the fifth PengVIn window, all later PengVIn windows and all Vodka windows. The first four windows had only the original numeric reads. For each window below 90% steady matching coverage the CSV retains the counts and startup evidence but omits age and presentation percentiles. Those windows are excluded from display comparisons. The coverage cutoff was chosen after seeing the reader issue.

The numeric data includes the sequence prefix through the last picture assembled by second 17 after the first JPEG response. This avoids counting a final encoder submission interrupted by Stop. Desktop captures cover about 23 seconds each, including the chooser transition. Results are from instrumented previews. The signed APK contains no timing probes. In particular the preview's GPU row read and the recorder's repeated compositor captures can affect timing.
