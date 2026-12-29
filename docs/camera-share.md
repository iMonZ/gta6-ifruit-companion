# Sharing camera bandwidth between two phones

**The test relay shortened pauses in recorded video overall. It did not consistently improve the live preview.** The recording spent less time holding pictures beyond 250 ms in all eight adjacent phone comparisons. Both phones had a longer worst pause and saved fewer changing pictures in total. Keep the per-viewer setting in the release build. For an important shot, close the other viewer and consider [saving a PC copy](camera-pro.md#save-a-second-video-from-the-pc).

The [later live game comparison](camera-share-live.md) led to an opt-in native relay setting. The default remains per viewer.

## Recorded motion and live preview

Each row combines four clips. The age columns average four per-window results. Age measures the latest picture at decoder handoff, including time spent holding an old picture. The starting point is the scheduled replay time. Screen scanout is outside this measurement.

| Phone | Budget | Time over 250 ms old | Age p95 | Saved fps | Changed pairs | Gaps over 250 ms | Excess hold | Worst gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Per viewer | 44.85% | 922 ms | 14.86 | 486 | 56 | 12.39% | 841 ms |
| Fold7 | Shared | 40.16% | 742 ms | 14.45 | 472 | 36 | 5.76% | 864 ms |
| REDMAGIC | Per viewer | 44.05% | 710 ms | 15.96 | 507 | 48 | 7.89% | 636 ms |
| REDMAGIC | Shared | 39.89% | 696 ms | 15.15 | 492 | 23 | 4.54% | 773 ms |

Excess hold counts only the part of a saved frame interval beyond 250 ms and divides the sum by the combined clip length. Changed pairs count consecutive frames whose 32 × 32 grayscale thumbnails differed by more than three levels on average. Saved fps is total frames divided by combined seconds.

- Across both handsets the shared policy reduced the number of long intervals from **104 to 59** and excess hold from **10.15% to 5.15%**. It also reduced saved fps from 15.41 to 14.80 and changed pairs from 993 to 964.
- In pairs one and two, both previews spent less time with pictures over 250 ms old. In pairs three and four both spent more. On Fold7 the change ranged from 23.38 percentage points better to 13.72 points worse. The 0.19-point difference in the third pair is too small to interpret. The best clock probes took 21.57–42.27 ms and before and after offsets differed by up to 9.35 ms.
- Mean TCP send rates fell from 2.90 to 2.79 Mbit/s on Fold7 and 3.18 to 2.97 Mbit/s on REDMAGIC. The router took over 100 ms to return 195 of 450 replies with the control and 173 of 445 with the shared policy. One sequence number was missing from the control probes. The longest interval between complete desktop pictures was 23.78 ms. The radio conditions varied across trials.
- All 16 phone files matched their transfer hashes. FFmpeg decoded 5,383 frames across 356.35 seconds with zero recording queue overflows. The race-enabled Go tests cover single and concurrent viewers, expiry, route changes, reader cleanup and the independent PC recording input. The same compiled test relay was used for all four shared windows.

The experiment supports a live comparison on both games. It cannot establish a benefit on a different network, with larger PengVIn pictures, or for a single viewer.

## What the relay changes

The [viewer count study](camera-path.md) found worse picture age when two phones recorded together. The current relay responds to a socket write lasting at least 80 ms by targeting 4 Mbit/s for that viewer for three seconds. Two congested viewers can therefore target 8 Mbit/s in total.

The [test relay](../scripts/benchmark/camera_share.go.in) divides a 6.4 Mbit/s target evenly among congested, secure viewers of the same timed camera route. For two phones this means 3.2 Mbit/s each. Each viewer keeps a separate admission clock. The existing 33–100 ms interval limits still apply. Actual throughput can differ from the target. The relay does not wait for another viewer or hold a lock while sending pictures.

A viewer leaves the group on reader exit, an untimed picture, expiry of its three-second backoff or 500 ms without new timed source input. A new route gets its first frame immediately. Healthy viewers, the local observer and the Android tile stream in the other direction are outside this policy. The optional PC recorder still sees source pictures before network pacing.

## Test conditions

We looped the [same moving Vodka footage](camera-class.md) at 44 Hz. Fold7 and REDMAGIC 9 Pro recorded simultaneously for about 22 seconds per window. Both received timed JPEGs over pinned HTTPS on the existing Wi-Fi router. Fold7 debugging used Wi-Fi, REDMAGIC used USB and there were no ADB port mappings. Both phones used the isolated build 51 preview with timing instrumentation. These are fixture replays. The [live PengVIn and Vodka measurements](camera-pan.md) used the earlier delivery policy.

We built both Linux relays with Go 1.27.5 and the same build flags. Each comparison used adjacent windows. Control ran first in the first and third pairs. The shared budget ran first in the second and fourth. We checked the running binary for every window and required positive sharing counts from both test streams. A separate local viewer and router round trips measured the [desktop and network path](camera-path.md).

[Reproduction instructions](../scripts/benchmark/README.md#compare-congested-viewers-sharing-a-budget) · [Relative timing data](camera-share.json.gz) · [Measurements by phone and window](camera-share.csv)
