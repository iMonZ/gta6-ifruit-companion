# Battery use while mirroring moving footage

**Sharing raised median sampled discharge current by 87 to 143 mA in these four trials.** The extra charge consumed by mirroring remains unresolved. None of the local playback windows had two charge decreases, so subtracting their gauge readings from the sharing readings would be misleading.

The [build 53 repeat](delivery.md#power-and-cleanup) captured a one-step difference on Fold7 with PengVIn and detected a mid-session change to USB power on REDMAGIC.

## Two-minute comparison

Each current column shows the median magnitude of 25 instantaneous readings in mA, followed by the middle half of the samples. Differences use the unrounded medians. These are whole-phone samples. The gauge can repeat readings, so the 25 samples are not independent. Charge columns show mAh and the number of counter decreases in parentheses. A dash means too few changes.

| Runner | Phone | Local mA | Sharing mA | Difference mA | Local mAh | Sharing mAh |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 234 (188–245) | 345 (323–375) | +112 | — (1) | 13.2 (3) |
| PengVIn | REDMAGIC | 138 (133–151) | 240 (226–246) | +102 | — (1) | — (0) |
| Vodka | Fold7 | 206 (175–255) | 348 (321–428) | +143 | — (1) | 13.2 (3) |
| Vodka | REDMAGIC | 139 (134–150) | 226 (222–237) | +87 | — (1) | — (0) |

All eight windows lasted 120.08–120.21 seconds and the player drew about 25 new source frames per second throughout. On Fold7, the gauge decreased in 4.4 mAh steps. Each full **Last stream** session reported 17.6 mAh over 145–146 seconds, including setup. The shorter windows captured three steps each. REDMAGIC showed no counter change during either sharing window and correctly reported too few changes in both sessions. Its single drops during local playback were 34 mAh on PengVIn and 24 mAh on Vodka. A delayed update may include earlier use.

For a better charge estimate, use much longer, repeated trials on battery with wireless or independent instrumentation and several gauge changes per condition. Match thermal state and alternate the order again. These observations cannot rank the handsets or predict battery life.

## Full sharing sessions

We selected Auto with hardware H.264. Each **Last stream** report ended on encrypted UDP. The report covers the whole upload interval, which includes time outside the paired samples. Encoder and relay timings show median / p95 in milliseconds from the final 256 observations. Slow replies count all timed H.264 acceptances over 250 ms. Refreshes count requests for another keyframe. Relay feedback includes time before the sender reads the reply. It cannot measure display latency.

| Runner | Sender | Seconds | JPEG / H.264 sent | Payload Mbit/s | Encode ms | Feedback ms | Slow / timed | Worst ms | Refreshes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | REDMAGIC | 145.7 | 5 / 3632 | 1.43 | 17.4 / 21.1 | 35.8 / 66.5 | 3 / 3617 | 264.6 | 13 |
| PengVIn | Fold7 | 145.3 | 5 / 3629 | 1.59 | 10.6 / 12.1 | 30.1 / 34.9 | 96 / 3628 | 926.4 | 0 |
| Vodka | Fold7 | 145.6 | 5 / 3635 | 1.74 | 7.8 / 11.3 | 32.1 / 37.3 | 0 / 3634 | 148.8 | 0 |
| Vodka | REDMAGIC | 145.6 | 5 / 3629 | 1.61 | 17.4 / 20.6 | 33.6 / 67.0 | 0 / 3621 | 185.9 | 8 |

All six game screenshots per stream showed advancing replay timestamps. Across the five intervals the source clock advanced about 140 seconds in each run. The PengVIn Fold7 report is a useful example of a recent p95 missing older delays. It showed 34.9 ms in the last 256 replies despite 96 slow replies over the whole session. We did not isolate the source of those waits. The Fold7 Vodka run also coincided with some desktop memory pressure. Neither a game ranking nor a network diagnosis follows from these four sessions.

## What we compared

One phone sent the Parkrun camera replay to the in-game Android tile. The other played the identical file locally. Then the phones swapped roles. PengVIn received REDMAGIC first and stock Vodka received Fold7 first. Each result compares a phone with **itself** on the same runner. Each condition ran once. This tests the cost of the full sharing path, including the companion, capture, encoding and radio traffic. Opening the phone camera or driving around the game could change the result.

The game executables matched the [queue study](queue-44.md). PengVIn 0.3.3 ran on Linux and stock Vodka ran under Proton Experimental with frame generation off. The two runners used disposable copies of the same save. Both phones ran Android 17. We used a local v1.0.0 candidate from `18d1fb5`. The following SHA-256 prefixes identify the actual test files.

| File | SHA-256 prefix |
| --- | --- |
| Packaged PengVIn plugin | `d8e2329d388cde23` |
| Packaged Vodka VISE plugin | `7b62a42fd1883772` |
| Android preview | `fc2dd96af9c9c7e4` |
| Test grid with footage | `f05667121c59092b` |

The companion preview used build 52 sources with a separate application ID, debug mode and a test signature. Only the permission-free test player was selected for Android capture. No personal apps were shared. Both players looped 252 frames at 25 fps with an app brightness request of 0.22. The brightness setting is local to the test player and does not guarantee equal luminance between screens.

Each phone used the router WLAN. Fold7 used wireless ADB and REDMAGIC had a USB data connection. Android reported no external power and discharging status on both. REDMAGIC's cable was physically present, so its power state is based on what Android can observe. We checked both routes, a connection to the game host from the sender, no ADB mappings, the foreground player and brightness at six points 28 seconds apart. The in-game source clock was checked separately on a private desktop. A local observer remained connected. Taking screenshots, running ADB and collecting gauges can affect timing and consumption. During the last trial we also checked the package and movie lists over ADB. These spot checks cannot rule out shorter freezes.

After the save loaded, each game needed a second attempt to open its phone before the tile was available. Both attempts preceded the measurements. We removed the two temporary packages from each handset and verified the original companion package paths and movie lists, all 108 original save hashes and the original plugin files. The local model service passed its health check after restoration.

## Reading the gauges

The test player samples every five seconds while visible. Each comparison uses 25 samples starting with the first reading at least five seconds after the trial marker. A stopped player, power connection, missing or increasing charge counter or discontinuous series invalidates a trial. Like the [companion report](stream-report.md#battery-report-in-build-39), analysis requires at least two decreases to report charge. Neither device provided a usable energy counter. We did not estimate watt-hours from battery voltage.

The [sample table](playback-charge.csv) retains relative times, source frame counts and device readings. Recalculate with Python 3.10 or later from the repository root.

```bash
python3 scripts/benchmark/playback_charge.py report docs/playback-charge.csv
```

The [test procedure](../scripts/benchmark/README.md#matched-playback-and-sharing) includes the optional test player build and log extraction. No test footage, gauge logger or window brightness override is added to the companion.
