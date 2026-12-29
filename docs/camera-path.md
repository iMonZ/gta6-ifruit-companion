# Camera Pro with one or two phones

**Keep default pacing and use one viewer for an important recording.** Closing the second viewer reduced the time spent on pictures older than 250 ms on both handsets in every block of this Wi-Fi replay. Pauses still occurred with a single phone. Enable [a second copy from the PC](camera-pro.md#save-a-second-video-from-the-pc) before a take you want to keep.

A [follow-up with a shared budget](camera-share.md) reduced long holds in recorded video but had mixed results for the live viewfinder.

## Where the delay appeared

The desktop kept receiving complete pictures with **no gap longer than 23.57 ms** across 21 windows. The router replied within 6.4 ms for all 330 samples with only the desktop viewer active. With default pacing and at least one phone streaming, 284 of 1,004 replies took over 100 ms. The longest took 917 ms. With pacing off, 432 of 1,007 replies took over 100 ms.

| Viewers with default pacing | Router replies over 100 ms | Longest round trip |
| --- | ---: | ---: |
| Fold7 | 55 / 335 (16.4%) | 607 ms |
| REDMAGIC | 89 / 333 (26.7%) | 885 ms |
| Both | 140 / 336 (41.7%) | 917 ms |

At each reply we checked the latest 10 ms phone sample. With default pacing the picture was over 250 ms old in **403 of 424** phone observations at slow replies (95.0%) and **197 of 916** at quicker replies (21.5%). Paired windows contribute one phone observation per handset for each reply. The timing association held in every recording when shifting the sample from 40 ms earlier to 40 ms later in 10 ms steps. At 40 ms later those rates were 61.8% and 13.2%. Clock alignment affects the size of the difference. The fastest clock probes per clip took 23.5–46.54 ms and the before and after offset estimates differed by up to 10.55 ms.

Delayed replies can arrive in groups. Consecutive pictures and replies are related, so these counts do not represent independent trials. One sequence number was missing in the final REDMAGIC-only probe train. It contributes no latency measurement. We retained out-of-order replies at their actual receipt times.

These observations implicate the shared wireless path under load. They cannot separate desktop queueing, radio contention, access point behavior, or the router's treatment of echo requests. Local playback excludes game rendering and the Android tile's reverse video path. We kept the existing relay settings.

## Viewfinder and saved video

Each row combines three clips. The age columns average the three window statistics. Saved fps divides total decoded frames by total clip duration. Gaps count intervals between saved pictures over 250 ms.

| Relay | Viewer | Other phone | Time over 250 ms old | Age p95 | Saved fps | Gaps over 250 ms | Longest gap |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Default | Fold7 | Stopped | 14.77% | 478 ms | 18.81 | 16 | 659 ms |
| Default | Fold7 | Watching | 43.71% | 904 ms | 15.07 | 37 | 1136 ms |
| Default | REDMAGIC | Stopped | 22.16% | 475 ms | 18.59 | 15 | 682 ms |
| Default | REDMAGIC | Watching | 45.16% | 817 ms | 15.95 | 33 | 727 ms |
| Pacing off | Fold7 | Stopped | 35.69% | 653 ms | 15.77 | 37 | 773 ms |
| Pacing off | Fold7 | Watching | 53.91% | 1808 ms | 12.49 | 52 | 1932 ms |
| Pacing off | REDMAGIC | Stopped | 54.11% | 851 ms | 13.04 | 60 | 1023 ms |
| Pacing off | REDMAGIC | Watching | 62.61% | 1171 ms | 11.89 | 56 | 1227 ms |

The default series had 101 long gaps across 12 clips, compared with 205 in the earlier opt-out series. Both the send buffer and pacing changed between series, so this comparison cannot isolate pacing alone. Across both series, all 24 transfers matched the handset hashes. FFmpeg decoded 8,096 frames over 532.27 seconds. No recording queue overflowed.

## What the timing shows

![Phone picture ages rise during bursts of delayed router replies. Desktop picture age stays close to zero.](camera-path.svg)

The chart shows the first paired recording with normal pacing. Each line shows the oldest picture age in successive 50 ms intervals, sampled every 10 ms. All four tracks use the same vertical scale. A rising line means the latest picture is getting older. The router dots mark when replies reached the PC. Several delayed replies can arrive together.

## How to repeat the comparison

We replayed 300 consecutive moving Vodka JPEGs at 44 pictures per second through the packaged Linux relay. The phones used a separate instrumented build 51 preview, secure Android pairing and HTTPS on the existing router Wi-Fi. Fold7 debugging was wireless and REDMAGIC 9 Pro debugging used USB. Neither phone used ADB forwarding. We kept the PC online. No phone camera, microphone, live game process or story save was involved in this replay. See the [live PengVIn and Vodka runs](camera-pan.md) for the recorded handset movements and in-game response measurements.

Each of two series contained three blocks with a Fold7 recording, a REDMAGIC recording and a simultaneous recording, rotating the order in each block. We collected about 22 seconds per window. The first series used the existing pacing opt-out. The second used the default, which also changes the HTTPS send buffer. Relay counters confirmed pacing on each default stream. Three desktop-only windows ran between series. The order balances viewer count within each series. Time of day and changing network load can affect comparisons across series.

For every window we timed complete pictures on a separate local HTTP stream through the same relay executable, routed through loopback. The replay creates a separate source clock per connection. The desktop stream checks continued delivery under load, without testing the phone's particular socket or TLS processing. A router echo request went out approximately every 200 ms. Replies are grouped by receipt time. We counted each reply once per window, even with two phones.

A phone picture's age starts at its scheduled replay time and ends at the sampling instant while it remains the latest decoder handoff. This includes time spent holding old frames. It excludes display scanout. A saved gap is the interval between two successive MP4 presentation timestamps. A slow router reply is a round trip over 100 ms. The two thresholds serve different purposes.

Use the [reproduction instructions](../scripts/benchmark/README.md#separate-desktop-delivery-from-wi-fi-delays), [relative timing traces](camera-path.json.gz) and [per-window results](camera-path.csv). The traces omit pictures, addresses, credentials and device identifiers.
