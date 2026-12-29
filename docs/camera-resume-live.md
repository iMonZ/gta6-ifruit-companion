# Camera Pro interrupted downloads in both games · build 55

**All four PC copies resumed after a deliberate break halfway through a JPEG.** We found 21 pauses longer than 250 ms in the original recordings and none in the copies. The longest interval in any copy was 95.21 ms. If a recording stutters, try [saving a PC copy](camera-pro.md#save-a-second-video-from-the-pc), stay in Camera after Stop and compare the two versions in [Last clip](camera-review-54.md).

This protects the saved movie. The live view can still stall. A full Wi-Fi outage can also close the viewing connection required for a [retry](camera-resume.md).

## Physical phones over router Wi-Fi

One take per combination on December 29, 2026. Each row compares two files from the same take. Long intervals are between consecutive MP4 presentation timestamps. The two files can start and end on different pictures.

| Game and phone | Original frames and duration | Original longest | Original over 250 ms | Copy frames and duration | Copy longest | Copy pictures inside original gaps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn · Fold7 cover | 908 in 40.68 s | 484.84 ms | 6 | 987 in 40.53 s | 95.21 ms | 51 |
| PengVIn · REDMAGIC 9 Pro | 946 in 38.55 s | 86.50 ms | 0 | 945 in 38.50 s | 86.49 ms | 0 |
| Vodka · Fold7 cover | 709 in 43.05 s | 491.78 ms | 6 | 861 in 42.92 s | 72.50 ms | 37 |
| Vodka · REDMAGIC 9 Pro | 610 in 39.02 s | 415.28 ms | 9 | 845 in 38.91 s | 69.21 ms | 54 |

We matched pictures by their game publication times. Each long interval had four to twelve copy pictures strictly between the two original samples. **141 of the 142 interior pictures never reached the phone recording queue** during live capture. One reached the queue and was skipped. No queue overflow was recorded. The two pictures bracketing 20 of the 21 long intervals reached the queue within 250 ms of each other. Looking only at Android arrival intervals would miss most of these gaps.

There were 23, 0, 14 and 21 intervals over 250 ms between consecutive phone reads, in table order. Those pauses can occur elsewhere in the recording. The data cannot separate desktop send delays, wireless buffering and phone-side scheduling. They provide no measure of physical input or panel latency.

## What happened at the retry

The preview read half of the next picture, closed only its download stream and let the normal retry code request the unfinished picture again. We checked the acknowledged offset and remaining count, ordered source timestamps and the interrupted JPEG's length against an independent desktop observer. The observer saw all 3,638 saved copy timestamps plus 1,964 others within the same windows. The [relay](../pengvin/ifruit-companion/native/camera_copy.go) samples the live feed and bounds storage at 24 MiB. A complete transfer covers the selected pictures.

| Game and phone | Complete before cut | Received on retry | Cut JPEG bytes | MP4 interval at join | Both files seen after Stop |
| --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn · Fold7 | 494 | 493 | 16,140 | 33.344 ms | 4.45 s |
| PengVIn · REDMAGIC | 473 | 472 | 10,086 | 38.100 ms | 5.09 s |
| Vodka · Fold7 | 431 | 430 | 30,504 | 47.478 ms | 11.60 s |
| Vodka · REDMAGIC | 423 | 422 | 31,445 | 43.122 ms | 11.22 s |

The last column is approximate. Timing began after the automated Stop tap and its 0.5 s wait, then polled the movie list roughly every 0.45 s. It includes encoding, transfer, saving and polling. We did not measure the retry delay separately. There was no uninterrupted control for download speed.

## Checking the timestamps

We verified both saved tracks at 90 kHz. For the phone file, we used the initial still at zero and each admitted encoder time. For the copy we subtracted the first publication time from each selected timestamp. Our initial 15 µs raw error check failed on REDMAGIC. Fold7 stayed within 6 µs. REDMAGIC's maximum errors were 108 µs for the PengVIn original and 103 µs for its copy, then 82 µs and 64 µs on Vodka. Copy samples exceeding 15 µs before and after the retry numbered 5 and 7 on PengVIn, then 1 and 30 on Vodka.

The [Android MP4 writer](https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libstagefright/MPEG4Writer.cpp#4154) can reuse the previous duration for small timing differences. We used PengVIn to choose one prediction per phone. Fold7 used direct rounding to 90 kHz. REDMAGIC included duration reuse with signed integer division. We kept both models fixed for Vodka and required exact agreement at every sample after conversion to FFprobe microseconds. All 6,811 timestamps and 31,383 samples from 32 earlier phone recordings matched. This explains the observed timing pattern without proving which code either device runs. The predictions apply to these captures only.

## Scope and repeatability

We used isolated copies of PengVIn on Linux (local build marked dirty, revision `921253f5`) and stock Vodka with VISE 0.9.8 under Proton Experimental, the same copied save and packaged companion plugins. Vodka ran with frame generation off and single-queue VKD3D. A second local viewer logged timestamps and JPEG sizes in RAM. The local language model was stopped during gameplay and restored afterward.

Both phones used a separate test-signed Android preview built from build 55, SHA-256 `39295d31d578ee61b46ab0b2a89ec6fc32c28415511262e992d130d1c9cd0e57`. We verified router routes and connected peers with no ADB forwarding or reverse tunnels. Fold7 debugging used Wi-Fi and REDMAGIC debugging used USB. We replayed six seconds of each phone's earlier motion six times through desktop game controls, alternating the direction. The game camera supplied the moving footage. We checked the recording indicator at both ends. This does not exercise fresh handset motion or a phone camera. Each original and copy matched its handset SHA-256, decoded completely as silent 512 × 512 H.264 and showed movement.

Separately, the signed bundled APK (`0664e5d639976aa68c28176d47eea56a621504faab68426965cc7d4b0ae139ba`) ran against each live game on an Android 16 emulator. The original, copy and recovered draft contained 110, 109 and 128 frames on PengVIn and 202, 201 and 181 on Vodka. All six files decoded with no interval over 250 ms. Opening and paused seek checks passed, including after force-stop and draft recovery. Earlier files stayed unchanged. Decoder warnings included “no frame”. Brief visual glitches between checks remain possible. These emulator runs used ordinary transfers. The [signed interrupted download fixture](camera-resume.md#compatibility-and-failure-tests) is a separate check.

[Repeat the analysis](../scripts/benchmark/README.md#interrupted-pc-copies-in-live-games) with the [relative timing archive](camera-resume-live.json.gz). Private recordings, pairing information and device identifiers are excluded. One trial per combination cannot rank hardware or establish reliability over repeated sessions.
