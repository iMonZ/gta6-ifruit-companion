# Packet pacing for the Android viewfinder

**The smaller send queue made the viewfinder less responsive.** In all eight paired comparisons across the two handsets, the test relay kept fewer bytes queued but increased the median picture age and time spent with a picture older than 250 ms. It also saved fewer changing pictures and more long pauses in every comparison. The packaged relay retains its socket settings.

## Live preview during replay

| Device | Policy | Send queue p95 | Unsent p95 | Median age | Age p95 | Time over 250 ms old |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Default | 148 kB | 95 kB | 183 ms | 899 ms | 43.81% |
| Fold7 | Paced | 62 kB | 49 kB | 300 ms | 681 ms | 57.56% |
| REDMAGIC | Default | 157 kB | 103 kB | 172 ms | 703 ms | 42.79% |
| REDMAGIC | Paced | 86 kB | 72 kB | 354 ms | 739 ms | 64.81% |

Each cell averages four recording windows. Queue sizes use decimal kilobytes. Send queue includes unacknowledged as well as unsent data. Age tracks the last picture handed from the decoder to the Android UI, sampled every 10 ms, including holds. The endpoint precedes screen presentation. Fold7's 95th percentile age improved in all four pairs even as its median got worse. Picking the better tail number would have selected the slower viewfinder.

## Saved H.264 recordings

| Device | Policy | TCP Mbit/s | Saved fps | Changed pairs | Gaps over 250 ms | Worst gap | Extra hold time |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Default | 3.03 | 15.30 | 489 | 45 | 1,136 ms | 11.25% |
| Fold7 | Paced | 1.97 | 10.41 | 350 | 102 | 705 ms | 17.62% |
| REDMAGIC | Default | 3.17 | 16.12 | 467 | 47 | 886 ms | 7.74% |
| REDMAGIC | Paced | 2.01 | 10.65 | 371 | 97 | 909 ms | 21.71% |

Extra hold time sums the portion of each interval above 250 ms and divides by total video duration. Changed pairs count adjacent decoded thumbnails differing by more than three grayscale levels on average. The TCP rate averages the observed sender byte rates including retransmission. Frame rate divides total decoded pictures by combined movie duration.

## What the experiment changed

We used one Linux x86-64 test relay with its normal pacing and 48 KiB socket buffer request. Only the experimental condition set two additional options on the accepted secure camera connection. The rate ceiling was 768,000 bytes/s (`SO_MAX_PACING_RATE`). The unsent threshold was 4,096 bytes (`TCP_NOTSENT_LOWAT`). This test evaluates them together. It cannot attribute the result to either option alone.

The socket readbacks matched both settings at every stream start. All 1,162 experimental TCP samples reported a 6.144 Mbit/s maximum. In 1,093 samples more than 4,096 bytes were waiting to be sent. The threshold controls when a writer can resume. A single write can queue more bytes. Reducing the waiting bytes did not ensure prompt delivery.

We ran the [same two-phone Vodka replay](camera-class.md#controlled-replay) over router Wi-Fi using 300 original JPEGs at 44 Hz, fresh connections, the same instrumented build 51 preview and order A B B A B A A B. A used the host defaults and B enabled both settings. No traffic class marking was applied. The fixture replaced live rendering. The two phones shared the link. Shortest clock probes ranged from 22.22 to 37.72 ms and before/after offset estimates differed by up to 37.78 ms. The Android recorder reported zero queue overflows. All 16 transfers matched their on-device hashes and FFmpeg decoded 4,662 pictures across 355.41 seconds.

[Individual measurements](camera-kernel.csv) · [Relative timing and socket data](camera-kernel.json.gz) · [Reproduction procedure](../scripts/benchmark/README.md#tcp-packet-pacing)
