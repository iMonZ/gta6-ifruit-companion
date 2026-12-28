# Camera Pro delivery comparison · December 28, 2026

We compared three ways to handle a slow camera stream from the game to the phone. Each phone recorded the game viewfinder as silent H.264. The network path carried JPEG pictures over HTTPS. This experiment does not measure the Android tile’s video stream in the opposite direction.

## How to read the results

A pause count treats a 260 ms interval and a one-second interval equally. The **time beyond 250 ms** column counts 10 ms for the first and 750 ms for the second. It sums that time across the clips and divides by their combined video duration. A lower percentage means less time spent holding a picture past the threshold. A low rate can still look uneven. Check it alongside frame rate, the worst gap and visible movement.

We used [the clip verifier](../scripts/benchmark/clips.py) to check packet timing, decode every file and count pairs of consecutive pictures whose grayscale thumbnails differed by more than three intensity levels on average. The frame rate is total frames divided by total clip duration. A source timestamp, Android read and desktop observation are different events. Their clocks are independent.

## Results

Each row contains four clips from two paired sweeps. The two replay blocks used separate controls.

| Test | Policy | Frames/s | Gaps over 250 ms | Worst gap, ms | Time beyond 250 ms | Changed pairs |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Replay A | Current | 14.38 | 32 | 1268 | 7.32% | 1291 |
| Replay A | Stronger backoff | 12.61 | 25 | 1112 | 6.19% | 1107 |
| Replay B | Current | 14.77 | 34 | 841 | 5.27% | 1293 |
| Replay B | Spaced writes | 12.59 | 58 | 1151 | 12.85% | 1132 |
| PengVIn | Current | 11.2 | 40 | 1073 | 6.91% | 777 |
| PengVIn | Stronger backoff | 10.86 | 25 | 1577 | 10.7% | 660 |
| PengVIn | Spaced writes | 9.34 | 51 | 1326 | 10.81% | 726 |
| Stock Vodka | Current | 17.95 | 26 | 1230 | 6.65% | 902 |
| Stock Vodka | Stronger backoff | 15.58 | 23 | 739 | 4.66% | 979 |
| Stock Vodka | Spaced writes | 15.39 | 50 | 1093 | 10.94% | 987 |

**Keep the current policy.** Spacing out writes increased time beyond the threshold in both games and its replay block. Stronger backoff helped in one replay block but cost frames. In PengVIn the pause count fell from 40 to 25 while time beyond the threshold rose from 6.91% to 10.70%. The longest pause grew by half a second.

In Vodka the stronger backoff reduced time beyond the threshold from 7.8% to 3.1% on Fold7, while REDMAGIC went from 5.5% to 6.2%. The average picture in those backoff windows was 22,692 bytes versus 18,630 in the controls. A single combination of handset and scene accounted for the aggregate improvement. Two windows per policy cannot establish a reliable benefit. Neither experimental policy is enabled in the packaged build.

Across all 40 clips we decoded 12,146 frames over 903 seconds with zero Android recording queue overflows. All 24 live clips showed at least 143 changing picture pairs. For PengVIn, mean JPEG size across the six desktop windows was 39,734 bytes and the maximum publication interval was 122 ms. For stock Vodka those figures were 19,203 bytes and 51 ms. The largest interval from completing one Android read to starting the next was 10.9 ms across the 40 clips. This leaves the long pauses in delivery unresolved. The data cannot separate radio loss, TCP congestion, scheduling and TLS effects.

## What changed

- **Current** (`base`) uses [the existing per-viewer policy](camera-pro.md#per-viewer-camera-pacing--build-21). A socket write lasting at least 80 ms starts a three-second interval targeting 4 Mbit/s with spacing between 33 and 100 ms.
- **Stronger backoff** (`low`) lowers that target to 2.6 Mbit/s for two seconds after a second slow write less than two seconds after the previous one. During that period the upper spacing limit rises to 112 ms. Each further pair refreshes the interval.
- **Spaced writes** (`shape`) keeps the current picture selection. For four seconds after a slow write, the relay spaces the starts of encrypted socket writes by the previous write size divided by 800,000 bytes per second, capped at 24 ms. Intentional waits are excluded from the slow-write timer.

The experimental relays ran in isolated test directories. The live relay checked a local policy selector every 100 ms. Before each recording we waited four seconds, checked the selected policy in the relay log and verified the record button on both phones. We kept the connections open within each game. This kept the active camera and TCP connections stable but did not reset congestion history.

## Test conditions

Both handsets used build 22 previews with a separate package name and test signing key. The Fold7 used wireless ADB and the REDMAGIC 9 Pro used USB ADB. Video ran through the normal Wi-Fi router. We checked both WLAN paths, peer connections to the HTTPS relay and empty ADB forward and reverse lists. Each pair shared a roughly 22-second recording window. The two clips in a pair are correlated observations.

The [replay](crossover-replay.csv) looped the same 300 moving PengVIn pictures at 44 pictures per second. Each pair used a fresh relay and new connections. Order was current, stronger, stronger, current, spaced, current, current, spaced. Compare each experiment against the two control windows in its own block.

The [live runs](crossover-live.csv) used the packaged build 22 plugins with the experimental Linux relay and copied saves on private displays. Frame generation was off, stock Vodka ran under Proton with a single graphics queue, and the local model service was stopped during gameplay. We left the truck, opened the camera on foot and applied the same reversing horizontal sweeps at JPEG quality 62. PengVIn ran current, stronger, spaced, spaced, stronger, current. Vodka ran spaced, current, stronger, stronger, current, spaced. The scenes differed in lighting and picture size. The desktop observer independently subscribed to the same camera route. Its counts and publication intervals apply only to the marked recording window and cannot determine exact handset packet loss.

See the [reproduction procedure](../scripts/benchmark/README.md#live-camera-pro-recording) for capture and timing definitions.
