# Smaller Camera Pro pictures at the same JPEG quality

**December 28, 2026.** The PengVIn and Vodka VISE plugins now build Huffman tables from the current camera picture. The format stays 512 × 1024 with a 512 × 512 moving viewfinder. The quality setting, chroma sampling, control area and route and timing markers stay the same. Normal phone pages retain their original encoding.

The change reduced camera JPEG size by **12.6% on PengVIn** and **25.1% on Vodka** across 564 sampled pictures. Each comparison used the same quantized picture, and every full RGB decode matched. The savings apply to the JPEG payload. Total network use also depends on how many pictures are delivered, retransmission and protocol overhead.

## Live picture sizes

The desktop observed 5,608 timed camera pictures in eight recording windows. We sampled the first and every tenth picture in each window, counted the original JPEG bytes and used `jpegtran` to write the same coefficients with standard Huffman tables. The standard column is the size of that reference encoding. The plugin column is the actual transmitted JPEG, including markers. Each row gives mean bytes and the reduction in total bytes for that sample.

| Game | Quality | Pictures | Standard | Plugin | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | 45 | 82 | 23,664 | 20,081 | 15.1% |
| PengVIn | 62 | 84 | 29,050 | 25,953 | 10.7% |
| Stock Vodka | 45 | 201 | 16,345 | 11,569 | 29.2% |
| Stock Vodka | 62 | 197 | 20,465 | 16,029 | 21.7% |

The lower half is a solid panel. Adding it to an independently encoded top square cost about 4,097 bytes per picture with standard tables. With optimized tables the difference averaged 2,324 bytes on PengVIn and 1,944 on Vodka. These estimates include the change to the whole picture's coding statistics. The 40 bytes of route and timing markers remain intact.

The [picture samples](camera-jpeg-payload.csv) also include both optimized and standard single-scan reference sizes for the full picture and top square. Vodka writes a separate sequential scan for each color component. Its actual size therefore differs slightly from the optimized single-scan reference. All 398 Vodka samples had three scans and all 166 PengVIn samples had one. Both phones displayed and recorded the streams.

## Encoding cost

The [paired encoder test](camera-jpeg-timing.csv) ran the actual Rust implementations on Linux. For each game and setting we decoded the first 200 frames of the first matching Fold7 clip to RGBA, restored the lower panel and encoded each input twice. The order alternated. All 800 pairs decoded to identical RGB values. Times include JPEG encoding on the test desktop and exclude GPU capture, delivery and handset playback. Vodka here uses its Rust encoder on Linux outside the Windows game process.

| Game | Quality | Standard median / p95 | Optimized median / p95 | Fewer bytes |
| --- | ---: | ---: | ---: | ---: |
| PengVIn | 45 | 0.65 / 1.28 ms | 1.17 / 2.08 ms | 15.1% |
| PengVIn | 62 | 0.67 / 0.75 ms | 1.26 / 1.37 ms | 10.5% |
| Stock Vodka | 45 | 2.68 / 2.94 ms | 3.64 / 4.39 ms | 33.6% |
| Stock Vodka | 62 | 2.71 / 2.81 ms | 3.70 / 4.01 ms | 26.4% |

PengVIn uses the optional `tj3Set` entry point in system TurboJPEG. If unavailable or rejected, it keeps the existing tables. The portable encoder remains available. Tests exercised a simulated missing entry point and a camera-to-phone transition on the installed library. Older systems still need physical qualification. Vodka changes its Rust JPEG encoder only for a tagged viewfinder. Both encode off the render thread.

## Moving camera over router Wi-Fi

We launched isolated game profiles with copied saves, packaged game plugins and the packaged Linux relay. The same instrumented Android build 28 previews recorded simultaneously on the Fold7 and REDMAGIC. We checked WLAN routes, established secure connections and empty ADB forward and reverse lists. Instrumentation used wireless ADB on Fold7 and USB on REDMAGIC. We paused the local model, captured desktop observations in RAM and restored the service, profiles and handset package lists afterward. Stock Vodka ran under Proton with frame generation off and one graphics queue.

Each game ran four reversing horizontal sweeps of about 22 seconds each. Quality order was 62, 45, 45, 62 on PengVIn and 45, 62, 62, 45 on Vodka. Each table row covers four [movies](camera-jpeg-live.csv). Saved fps uses total frames and total duration. The age columns average per-clip measurements of the latest decoder handoff sampled every 10 ms, including holds. They exclude UI drawing and physical scanout.

| Game | Phone | Saved fps | Gaps over 250 ms | Worst gap | Mean p95 age | Time above 250 ms age |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 17.30 | 3 | 303 ms | 331 ms | 8.1% |
| PengVIn | REDMAGIC | 17.42 | 3 | 463 ms | 301 ms | 6.7% |
| Stock Vodka | Fold7 | 19.57 | 24 | 727 ms | 587 ms | 25.0% |
| Stock Vodka | REDMAGIC | 18.85 | 30 | 820 ms | 550 ms | 26.8% |

All 16 MP4s passed transfer hash, full FFmpeg decode, single-track and timing checks. They contained 6,572 frames over 359.42 seconds, with at least 214 changed thumbnail pairs each. No recording queue overflowed. All 8,230 handset reads matched desktop observations. Replaying the queue reproduced every saved timestamp within 84 microseconds. In all 60 [long intervals](camera-jpeg-intervals.csv), the desktop saw intermediate pictures missing from the handset reads. The relay selects pictures per viewer. Missing IDs alone cannot diagnose radio loss.

Clock estimates used four probes before and after each window. Shortest round trips ranged from 21.15 to 33.63 ms and the largest estimated offset change was 11.46 ms. See the [clock method](camera-clock.md#collection-and-checks), [relative observations](camera-jpeg-live.json.gz) and [reproduction instructions](../scripts/benchmark/README.md#camera-jpeg-size-and-encoding-time). The [previous live runs](camera-clock.md#live-game-recordings) used different windows, lighting and Wi-Fi conditions. Only the matched picture tests isolate the encoding change. Live delivery stalls remain open, especially on Vodka.

## Tested packages

These are local 1.0.0 preview archives. The Android production APK was unchanged. Physical testing used separate preview packages. The legacy Vodka source kit, Bogdy, browser clients and phone-to-game Android tile were outside this experiment.

| Artifact | SHA-256 |
| --- | --- |
| PengVIn Linux archive | `a9b04bf46b8e8adbbbe4c61c307cac97e7fc9173b1dae1940eeff9ed90eedca7` |
| Vodka VISE ZIP | `71c6e9cc6ab0034c210eaf13872e2a62d13832e779f4dce4c20d9753a45683f4` |
| Linux relay | `f42f269e4620b3b3c7c9516acf61b18f93ac83be5605c478288bcecfee1895d3` |
