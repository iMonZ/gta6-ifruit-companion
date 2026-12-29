# Camera Pro Wi-Fi traffic class test

**Keep the system default.** Giving the camera connection a video traffic marking did not consistently improve delivery. On REDMAGIC the marked runs saved fewer changing pictures in every adjacent comparison. Fold7 had a shorter worst pause but spent more time showing old pictures on average. The test relay stays separate from the release.

## What the phones received

Each row combines four recordings. Age measures the latest picture handed to the Android UI by the decoder, including time spent holding it. We sampled it every 10 ms. We averaged the four per-recording median ages, 95th percentiles and percentages separately. Throughput averages the TCP send rates including retransmission.

| Phone | Socket marking | Median age | 95th percentile age | Time over 250 ms old | TCP Mbit/s |
| --- | --- | ---: | ---: | ---: | ---: |
| Fold7 | Default | 178 ms | 872 ms | 42.29% | 3.08 |
| Fold7 | CS4 | 221 ms | 778 ms | 46.58% | 3.01 |
| REDMAGIC | Default | 200 ms | 705 ms | 43.85% | 3.22 |
| REDMAGIC | CS4 | 253 ms | 760 ms | 50.68% | 2.88 |

This measures delivery to the decoder handoff. Physical display timing, touch response, power consumption and live game rendering were outside the experiment. The clock estimate used four uptime probes before and four after each recording. The shortest round trips ranged from 26.58 to 36.83 ms. The two clock offset estimates differed by up to 22.93 ms. Path asymmetry can bias the results.

## What the phones saved

| Phone | Socket marking | Frames | Saved fps | Changed pairs | Gaps over 250 ms | Worst gap | Extra hold time |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Default | 1,401 | 15.73 | 497 | 39 | 1,068 ms | 9.52% |
| Fold7 | CS4 | 1,391 | 15.65 | 479 | 44 | 977 ms | 7.80% |
| REDMAGIC | Default | 1,438 | 16.17 | 482 | 40 | 773 ms | 6.69% |
| REDMAGIC | CS4 | 1,341 | 15.07 | 446 | 53 | 977 ms | 9.30% |

Extra hold time sums the portion of each recorded interval beyond 250 ms and divides by total video duration. A 600 ms gap contributes 350 ms. Changed pairs count consecutive 32 × 32 grayscale thumbnails whose mean absolute difference exceeded three intensity levels. Both metrics describe saved files. A delayed picture can still take its original place in the movie.

The first marked trial reduced time showing old pictures on both phones. The second increased it on both. Across all four adjacent comparisons, marking reduced that percentage twice on Fold7 and once on REDMAGIC. A single run would have been misleading. The two phones shared the wireless link, so observations are related.

## Controlled replay

- The [previous in-game comparison](camera-pan.md) found long delivery gaps while the source kept publishing pictures. We took 300 consecutive desktop JPEGs from the moving Vodka viewfinder during Fold7 recording A, starting about 13.7 seconds after the first queued picture. Their original publication gaps peaked at 40.99 ms. The 6,858,744 bytes of source data had concatenated SHA-256 `db9178067bb938e2b0bf208fcfae690ad4c0f22ad0490195f9b33b7ffee56a5f`.
- The desktop fixture looped those pictures at a fixed 44 Hz through the native relay. We replaced route and publication markers and verified that every compressed picture payload matched the original. The fixed rate changes the timing. The test stresses simultaneous camera viewing and recording. The earlier in-game comparison used one phone at a time.
- Both phones received the viewfinder over pinned HTTPS on the Wi-Fi router, with a wireless desktop, wireless debugging on Fold7 and USB debugging on REDMAGIC. The checks covered active handset peers, Wi-Fi routes, and empty ADB forward and reverse lists. An instrumented build 51 preview logged camera timestamps. Its APK SHA-256 was `d53852128b7b348c580b7b6b60cc9c775c5f36051898aede91b4f1b4fbcd768c`.
- We restarted the fixture, relay and preview processes between 22-second recording pairs. The order was default, marked, marked, default, marked, default, default, marked. The Linux test relay read back DSCP 0 or 32 at the start of each secure timed stream. The 2,314 TCP samples confirmed a single stable stream per phone in each window. The readback does not establish how the driver or access point handled the marking. No system or router setting changed.
- All 16 transfers matched their handset SHA-256 values. FFmpeg decoded all 5,571 frames covering 355.87 seconds. Each clip had its opening picture and every admitted sample. No recorder queue overflowed. The longest read took 1,122 ms. The largest interval from the end of a read to the next read was 14.87 ms. A read includes network delivery, TLS, parsing and scheduling.

After verification we removed the 16 test movies and both temporary preview installations. The companion package paths and movie lists matched the preflight checks.

See the [per-recording data](camera-class.csv), [relative traces](camera-class.json.gz) and [reproduction commands](../scripts/benchmark/README.md#linux-camera-traffic-class-comparison). The traces exclude the original footage, absolute clocks, addresses and pairing details.
