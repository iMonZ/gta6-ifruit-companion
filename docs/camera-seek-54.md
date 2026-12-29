# Camera Pro playback during live gameplay · build 54

For player instructions and a comparison with a deliberately interrupted stream, see [Find a pause in a recording](camera-review-54.md).

**All ten recordings played and showed the expected view after seeking.** The four physical phone recordings still contained six gaps over 250 ms. Five were on Vodka. One short recording per combination is insufficient to rank runners or phones.

| Live game | Android preview | Duration | Frames | Longest interval | Intervals over 250 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 cover | 10.27 s | 252 | 267 ms | 1 |
| PengVIn | REDMAGIC 9 Pro | 8.64 s | 207 | 129 ms | 0 |
| Vodka | Fold7 cover | 12.26 s | 229 | 319 ms | 2 |
| Vodka | REDMAGIC 9 Pro | 8.99 s | 135 | 463 ms | 3 |

On the Fold7 running against Vodka, the seek target of 6.130 s fell between pictures at 5.933 s and 6.252 s. The nearest picture was 122 ms beyond the target. Its correlation with the paused screen was 0.9997, compared with 0.3541 for the opening.

The signed emulator runs produced six files with 904 frames and no interval over 250 ms. Both runs logged decoder initialization and “no frame” warnings. Independent decoding and the two screen checks passed for all files. A brief playback glitch between checks could go undetected. Across the emulator and phones we decoded 1,727 frames. The lowest correlation was 0.9959 at the opening and 0.9799 after seeking.

## What we checked

On December 29, 2026 we loaded the local 1.0.0 preview plugins into separate copies of PengVIn 0.3.3 on Linux and stock Vodka with VISE 0.9.8 under Proton Experimental. Both started from the same copied save, with frame generation off. We checked the loaded plugin against each package and connected one Android client at a time. A second, local observer read the game stream continuously and logged publication times in RAM. We paused the local model during gameplay to reduce competing memory use.

- **Signed Android app.** Each running game served the APK to a fresh Android 16 x86-64 emulator. SHA-256 was `aba227b83fe4b6381f2c4f75071bc37270761b903e55cb2a7d7e77703482251d`. We panned by swiping in Android, stopped with a simulated volume-down key and reviewed the phone recording and its PC copy. We stopped the app during a second take, reopened it, saved the interrupted recording and checked that the first two files were byte-for-byte unchanged.
- **Physical phones.** We used separate test-signed preview apps built from the same sources and resources, with a different package name. The Fold7 cover and REDMAGIC 9 Pro received live game video over router Wi-Fi. We checked the wireless routes and active peer connections with no ADB forwarding or reverse tunnels. Debugging used Wi-Fi on Fold7 and USB on REDMAGIC. We replayed six seconds of each handset's earlier motion through the desktop camera control, between taps on the phone's Record button. We checked the red indicator before and after each pan. This exercises reception, recording and review. It does not time live sensor input or capture video from a phone camera.

We checked each export against its Android SHA-256, decoded the entire silent 512 × 512 H.264 track with FFmpeg and checked for visible changes. We compared the recording details and the presence and time of **Review gap** with the sample timestamps for that file. The [controlled gap test](camera-review-54.md#physical-phones-over-router-wi-fi) covers pressing that button.

## How we checked the picture

1. Let the movie finish. Check that the player offers **Replay** and displays the first picture.
2. Tap the center of **Playback position**. Check that playback stays paused and offers **Play**.
3. Crop a screenshot to the actual video bounds. Compare its 64 × 64 grayscale thumbnail with pictures decoded independently from the MP4. Require visible detail, a Pearson correlation of at least 0.90 and an improvement of at least 0.02 over the opening picture.

In the [per-file measurements](camera-seek-54.csv), `first` measures the return to the opening picture. `target` is half the track duration in seconds, including the final sample. `matched` is the timestamp with the highest correlation within 100 ms of the target, including the nearest picture if the target falls in a longer gap. `correlation` and `opening` compare the paused picture with this candidate and the opening picture respectively. Consecutive pictures can look alike. The difference between these timestamps cannot establish seek latency or the exact displayed frame.

`changes` counts consecutive 32 × 32 thumbnails whose mean absolute difference exceeded three grayscale levels. `max_ms` and `over250` describe the longest interval and the number of intervals over 250 ms between saved pictures. Those timestamps cannot identify the source of a stall.

## Did the game stop producing pictures?

The local observer received other pictures between the publication times of both frames bounding every long gap. On REDMAGIC's longest gap the observer saw 19 additional pictures. Its largest interval between source timestamps in that period was 27.3 ms. We can rule out a pause of that length in game publication. We cannot determine which pictures the relay sent to that phone or where they were skipped. The observer has its own connection and may miss pictures too.

| Game and phone | Gap start | Interval | Intervening pictures seen locally | Longest observed publication interval |
| --- | ---: | ---: | ---: | ---: |
| PengVIn · Fold7 | 7.639 s | 267 ms | 6 | 51.6 ms |
| Vodka · Fold7 | 5.933 s | 319 ms | 15 | 23.8 ms |
| Vodka · Fold7 | 8.834 s | 296 ms | 12 | 27.8 ms |
| Vodka · REDMAGIC | 0.200 s | 463 ms | 19 | 27.3 ms |
| Vodka · REDMAGIC | 3.445 s | 310 ms | 12 | 29.6 ms |
| Vodka · REDMAGIC | 6.100 s | 276 ms | 11 | 24.9 ms |

The [recording queue](../android/src/com/gta6/ifruit/ClipQueue.java) normally preserves relative publication times. To compare the clocks, exclude the initial picture already on screen when recording starts. Find a single offset for each track that matches the most timestamps within 8 µs, allowing for MP4 rounding. Require 90% coverage, fewer than half as many votes in any disjoint window, and matches at both ends of every long interval. The strongest competing window had at most six votes per recording. We matched 251/251 and 203/206 samples on PengVIn, then 228/228 and 133/134 on Vodka, in Fold7 and REDMAGIC order. The four unmatched timestamps remain unexplained. This comparison uses timing alone. It cannot identify identical pixels or prove end-to-end delivery.

### Repeat the analysis

Run the [signed test](camera-signed.md#repeat-the-checks-locally) on a disposable emulator with a live game. To reproduce the table above without a game or phone, use Python with NumPy and the [relative timestamp data](camera-seek-54.json.gz). The file contains one series of timed game publications per runner and the FFprobe presentation timestamps of each handset recording, all in integer microseconds relative to each series' own start. No device identifiers, footage or pairing data are needed.

```sh
python3 scripts/benchmark/clip_publication.py docs/camera-seek-54.json.gz
python3 -m unittest discover -s scripts/benchmark -p test_clip_publication.py
```

The first Fold7 setup on PengVIn stopped before recording because the Python environment lacked Pillow. We resumed with Pillow installed in the system interpreter. After verifying the transferred movie hashes, we removed the four test movies and the two temporary apps. The iFruit package paths and movie lists matched their initial inventories. The local model passed its health check after restart. We removed the copied game profiles and verified all 108 original save checksums. The daily-use Android apps were left in place. These tests do not qualify a physical app upgrade, long sessions, the open Fold7 screen or native Windows.
