# Bogdy VIctory AMD with two Android phones

**December 28, 2026 · 1.0.0 preview, Android build 27.** The [runner remains experimental](compatibility.md#bogdy). We used a separate game profile, copied save, VISE 0.9.8, Proton Experimental, RX 7900 XTX and a private 1920 × 1080 desktop. Frame generation was off. We paused the local model during play and recorded desktop measurements in RAM.

For the later tests of Camera taps during the opening animation, see [Bogdy phone wake](bogdy-wake.md).

## Setup and pairing

A fresh cache had compiled 4,376 of 83,497 pipelines when we stopped that run. We used a copy of the matching runner cache for gameplay. The game started the packaged relay with a selected private address, automatic startup enabled and the browser suppressed. The game API stayed on loopback. We verified the relay's process ownership and compared the APK download byte for byte with the signed package.

Both phones timed out on the default Android TCP port, 9768, even though the desktop listener was present. The same router path worked on 53317. We set `IFRUIT_ANDROID_PORT=53317` for these tests without changing the web port or any firewall rules. We did not isolate which network component blocked 9768. See [network setup](guide.md) to choose an available port.

The isolated previews used the app source with a separate package ID and debug signature. Each handset received its own in-game QR link. We decoded the image on the PC, matched the advertised endpoint and certificate digest to the running relay, then opened the link on Android. This exercises the pairing link and skips the optical scan. Repeat redemption returned HTTP 403. Both clients reached the PC over router Wi-Fi. ADB used USB for REDMAGIC and Wi-Fi for Fold7, with no forwarding or reverse tunnels.

## Camera Pro

Both phones recorded the same moving game camera during two 22-second pans on foot. We issued 640 look inputs per pan. The [four MP4 files](bogdy-clips.csv) had a single 512 × 512 H.264 track each, increasing timestamps and visible motion. We checked each transfer against the device digest, retried one interrupted Fold7 transfer, and decoded every frame using [the clip checker](../scripts/benchmark/clips.py) with `--motion`. The table measures spacing between recorded frames.

| Phone | Take | Frames | Median gap | p95 gap | Longest gap | Gaps over 250 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | 1 | 422 | 36 ms | 150 ms | 468 ms | 10 |
| REDMAGIC | 1 | 390 | 36 ms | 199 ms | 1,159 ms | 14 |
| Fold7 | 2 | 407 | 37 ms | 184 ms | 460 ms | 13 |
| REDMAGIC | 2 | 405 | 37 ms | 203 ms | 450 ms | 12 |

The files saved successfully. The 49 long gaps still interrupt motion. This test cannot distinguish network delays from game capture or handset recording delays.

## Driving and touch

The first tap on the Android tile soon after loading in the parked truck missed. A 180 ms press after leaving the truck opened it. The same press also worked later in the truck. With the private tile open and no active stream, a remote lock request returned HTTP 409. Local Back closed it.

Entering the truck brought up both dashboards and navigation notifications. Both cleared when we left. With a pin away from the road, the phones reported direct distance (376 m or 0.23 mi). Moving the pin onto the road produced turn guidance. While reversing, the game changed the next maneuver and both handsets followed it. We matched the readouts to recent host samples collected approximately every 100 ms. The screenshots do not establish a precise notification delay.

| Game speed, instruction and remaining road distance | Fold7 cover | REDMAGIC |
| --- | --- | --- |
| 6.533 m/s, keep right in 777.83 m, 1,162.86 m left | 15 mph, 0.48 mi, 0.72 mi left | 24 km/h, 778 m, 1.2 km left |
| 15.499 m/s, turn left in 42.45 m, 549.36 m left | [35 mph, 139 ft, 0.34 mi left](images/bogdy-turn-fold.png) | [56 km/h, 42 m, 549 m left](images/bogdy-turn-redmagic.png) |

## Android tile video

We shared only the test player, looping 25 fps [Parkrun footage](camera-latency.md) with a millisecond timestamp strip. We selected hardware H.264 and Auto and checked the live Android report, the game window owner and the plugin log for direct D3D12 presentation. Each row is a separate session. The first pass ran REDMAGIC then Fold7. After updating the saved pairing marker logic, we reinstalled the packaged plugin in the copied profile and reversed that order.

The report counts pictures the phone sent over the full session. Its encoder and relay timings cover up to the last 256 observations. We sampled a shorter window of the game desktop and estimated the age of the visible timestamp, including repeated pictures. The first REDMAGIC crop missed the strip (13 plausible samples out of 904). We discarded that window and moved the 570 × 240 crop from (1020, 290) to (1090, 290). We used the corrected position for all reported windows.

The [decoder](../scripts/benchmark/read_strip.py) read the visible timestamp. We accepted a contrast margin of at least 25 and an apparent age from zero to under five seconds. The desktop sample time was the midpoint of each capture. We aligned it to Android elapsed time using the shortest of six ADB uptime reads, three before and three after sampling. This uninstrumented preview has no encoder input log to verify each timestamp. The estimates include capture and clock uncertainty. They should stay separate from the [matched encoder measurements](flight-video.md). These checks do not measure physical display scanout, touch latency or handset energy.

| Pass | Phone | Window | Usable samples | Distinct timestamps | Median age | p95 age | Max age | H.264 over encrypted UDP, full session |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | REDMAGIC | 32 s | 836 / 885 | 669 | 105.7 ms | 135.2 ms | 153.8 ms | 1,713 |
| 1 | Fold7 | 55 s | 1,570 / 1,597 | 1,273 | 73.1 ms | 96.9 ms | 119.1 ms | 1,529 |
| 2 | Fold7 | 45 s | 1,284 / 1,341 | 1,024 | 81.0 ms | 106.4 ms | 265.4 ms | 1,215 |
| 2 | REDMAGIC | 45 s | 1,223 / 1,304 | 940 | 105.3 ms | 135.0 ms | 154.7 ms | 1,206 |

Each [session report](bogdy-video.csv) included five JPEGs over TLS. The phones reported H.264 over encrypted UDP for the rest. Average payload ranged from 1.63 to 1.74 Mbit/s. In pass 2 the Fold7 reported six refresh replies and the REDMAGIC two. The Fold7’s 265 ms maximum warrants a longer trace. The two short sessions per phone do not establish a cause or demonstrate TCP fallback on this runner.

## What ran

| Component | SHA-256 |
| --- | --- |
| Pass 1 ASI, including Camera Pro and driving | `ca378af2f1fa52735a4d9a59cf759c42bbd5f57a81cf8a47c42001dab1bd8b2e` |
| Pass 2 ASI, final package, pairing and video repeat | `437c1df84697e22ca9dd6bb96437ec76a2e253b275448352f33ba9220bbb00f2` |
| Signed APK served by the relay | `f67b0ed6aa76fedfb2256d44cabdc952be616e88000fc3ad913c22b172f84ba4` |

We removed the verified test recordings from the handsets and removed both temporary apps after each pass. The original iFruit package lists matched. The live runner, prefix and saves were outside the test profile. A physical upgrade of the signed app, a physical fold transition, and sustained sessions remain unverified here.
