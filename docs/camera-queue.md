# Camera Pro and the Linux send queue

**December 28, 2026. Keep the packaged relay unchanged.** Waiting for outstanding TCP data helped with large pauses in recordings. It also increased time spent in shorter holds, saved 23% fewer frames and kept old pictures on the live viewfinder longer. This experiment remains available as a separate test build.

## What we changed

In the [live camera study](camera-clock.md#live-game-recordings), the desktop saw pictures missing from the phone's input in 143 of 145 long gaps. We tested whether acting before a socket write blocks could help. The packaged relay limits the socket send buffer and paces a viewer after a write takes at least 80 ms. The test relay also checks the Linux send queue before starting each timed JPEG on a secure connection.

When more than 12 KiB remains outstanding, the writer waits up to 120 ms for the queue to drain. It checks every 6 ms and whenever a complete replacement picture arrives. The newest replacement wins. A route change or an untimed picture ends the wait immediately. The game reader keeps running. A wait of 80 ms or more also triggers normal pacing. The limit applies before starting a picture. Once a JPEG is in flight, the writer must finish it. The 12 KiB threshold therefore does not cap the amount of outstanding data.

## Paired Wi-Fi replay

Each row combines four recordings. The queue and age columns average per-window statistics. Saved fps divides total frames by total video duration. An old viewfinder picture is one whose scheduled publication time is more than 250 ms in the past at the sampling instant.

| Phone | Relay | p95 send queue | TCP data rate | Median age | p95 age | Time with old picture | Saved fps | Saved gaps over 250 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Packaged | 135 kB | 3.58 Mb/s | 98 ms | 701 ms | 29.70% | 14.97 | 32 |
| Fold7 | Experimental | 98 kB | 2.60 Mb/s | 158 ms | 629 ms | 36.92% | 11.48 | 4 |
| REDMAGIC | Packaged | 133 kB | 3.55 Mb/s | 99 ms | 601 ms | 28.41% | 14.95 | 34 |
| REDMAGIC | Experimental | 88 kB | 2.58 Mb/s | 177 ms | 607 ms | 38.01% | 11.46 | 5 |

Compare the adjacent pairs of trials 1–2, 3–4, 5–6 and 7–8 on each phone. In all eight comparisons the experimental p95 send queue was smaller. All eight also had fewer changing thumbnail pairs, lower saved fps and less recorded time beyond 250 ms. Mean p95 age hides variation. It improved in seven comparisons, but the last REDMAGIC trial rose from 478 to 804 ms. In six comparisons the preview spent more time above 250 ms. Both phones shared the wireless link, so these comparisons are related.

## Why the pause threshold matters

For each interval, count only the portion longer than the cutoff, then divide the sum by total movie duration. For example, a 400 ms interval contributes 300 ms at a 100 ms cutoff and 150 ms at a 250 ms cutoff. This sensitivity check followed the initial comparison. No single threshold measures subjective smoothness.

| Cutoff | Packaged | Experimental |
| ---: | ---: | ---: |
| 50 ms | 29.13% | 44.58% |
| 80 ms | 16.58% | 26.33% |
| 100 ms | 14.11% | 18.03% |
| 150 ms | 11.00% | 3.62% |
| 200 ms | 8.35% | 1.12% |
| 250 ms | 6.21% | 0.80% |

The packaged relay saved 2,666 frames in 178.20 seconds. The experiment saved 2,049 frames in 178.60 seconds. Its longest interval fell from 886 to 614 ms across both phones, although REDMAGIC's own maximum grew from 568 to 614 ms. The mean per-clip p95 interval increased from 125 to 165 ms. The recorder can preserve earlier source times on a delayed batch. The viewfinder cannot undo time already spent showing an old picture.

## Evidence and limits

We replayed the same 300 moving pictures from a PengVIn recording at 44 Hz through a private loopback game fixture. The two physical phones received HTTPS camera streams over the normal router WLAN from a Wi-Fi desktop. Both used the same instrumented build 28 preview. Fold7 used wireless ADB and REDMAGIC used USB. We checked WLAN routes, established handset connections and empty ADB forward and reverse lists. This tests game-to-phone delivery under repeatable source motion. It does not exercise live game rendering or measure touch response, scanout or energy use.

We used fresh relay and handset connections for each 22-second recording pair, with packaged A and experimental B in order A B B A B A A B. Both had normal pacing and stream diagnostics enabled. The candidate also logged each wait. The model service stayed running. Socket samples came from Linux roughly every 150 ms. Data rate uses the change in TCP bytes sent, including retransmission, over the observed span. Send-Q includes unacknowledged and unsent bytes. Slow acknowledgement alone cannot establish where a delay occurred.

The decoder age estimate uses the latest handoff every 10 ms, including holds, and four uptime probes before and after each clip. Shortest round trips ranged from 24 to 42 ms. The largest change between offset estimates was 29.7 ms. Clock asymmetry and final UI presentation remain unknown. All 16 MP4s passed transfer hash, packet timing, full FFmpeg decode and movement checks. No recording queue overflowed.

See [individual clips](camera-queue.csv), [relative socket samples, decoder handoffs and movie timestamps](camera-queue.json.gz) and [reproduction instructions](../scripts/benchmark/README.md#linux-camera-send-queue-comparison). The archive contains no video, phone addresses or credentials.
