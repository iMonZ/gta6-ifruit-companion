# Android H.264 latency on moving camera footage

This test measures Android screen sharing into the in-game Android tile. The reverse stream uses the same 512×1024 canvas, AVC baseline profile, 1.8 Mbit/s target, no B-frames, pinned TLS connection and software decoder in both versions. The forward game-to-phone stream is unchanged.

## Why change the encoder

The earlier version converted RGBA to YUV in a Java loop and polled MediaCodec for 35 ms. If an output missed that window, the next capture could be submitted before the previous output was drained. Matching input and output presentation timestamps showed REDMAGIC repeatedly uploading the preceding picture. Other sessions returned the current picture immediately, so we retained both kinds of baseline.

The update uses a recordable [MediaCodec input surface](https://developer.android.com/reference/android/media/MediaCodec#createInputSurface()) with a private OpenGL ES context on the existing share worker. Android handles color conversion. The worker drains one complete encoded picture before submitting another. A combined deadline across format changes, codec headers and output allows 250 ms for the first picture and 120 ms thereafter. No output within that budget triggers JPEG for the session. These are ceilings on output waits, not delays added to every frame. Capture still uses the newest available image.

## Camera replay

We used the 720p50 [Parkrun camera sequence from Xiph's test collection](https://media.xiph.org/video/derf/) as repeatable footage, with no access to either phone's camera. A local test app replayed a portrait center crop at 25 fps and drew an Android monotonic timestamp with each new picture. The same signed test player ran in all comparisons. The regular companion APK contains neither footage nor timing instrumentation.

- Two Android preview builds used the original encoder from commit `7d90b77` and the new surface path. Timing probes sampled the synthetic clock stripe from the fitted bitmap, recorded encoder start and input presentation time, and matched each hardware output to its own input. Both handsets reported `c2.qti.avc.encoder`.
- Each 21-second window covered about two loops during gameplay in private 1920×1080 Linux Sway sessions. Stock Vodka ran under Proton with VISE. The native relay ran as a separate process. TLS reached the PC over Wi-Fi on TCP 53317. We checked the peer IPs, the wlan0 routes and the absence of forward and reverse ADB rules. ADB only handled the test harness and timing.
- **Encode** starts just before preparing the bitmap for the codec and ends at encoded output. **Encode to display** ends at the first desktop capture showing that timestamp, counting each observed picture once. **Frame age** runs from drawing the test picture on Android to each accepted desktop observation, including repeats. It captures freezes that a per-picture statistic can miss.
- The capture midpoint and shortest of three Android uptime probes align the two clocks. The handset-only encode measurement needs no clock alignment. Capture cadence, sample rejection, clock asymmetry and uptime granularity affect cross-device estimates. These timings exclude panel scanout, camera sensor latency and physical touch. Small differences can be measurement noise.

## Direct Wi-Fi results

Values are milliseconds, median / p95, except for the final column. The [CSV](camera-090-wifi.csv) includes counts, clock probes and desktop frame times. The trial number refers to a run of that codec on that handset and port.

| Game | Phone | Encoder | Encode | Encode to display | Frame age | Mbit/s |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | Original | 27.0 / 34.0 | 90.9 / 118.2 | 154.6 / 193.3 | 2.13 |
| PengVIn | Fold7 | Surface | 16.0 / 20.0 | 85.4 / 113.7 | 144.9 / 188.7 | 2.165 |
| PengVIn | REDMAGIC | Original | 69.0 / 98.0 | 138.5 / 174.6 | 210.7 / 1069.9 | 2.008 |
| PengVIn | REDMAGIC | Original repeat | 42.0 / 49.0 | 115.4 / 158.3 | 197.0 / 267.1 | 1.855 |
| PengVIn | REDMAGIC | Surface | 20.0 / 24.0 | 91.4 / 117.4 | 165.7 / 202.8 | 2.253 |
| PengVIn | REDMAGIC | Surface repeat | 19.0 / 24.0 | 94.3 / 124.2 | 164.0 / 205.4 | 2.123 |
| Vodka | Fold7 | Original | 26.0 / 34.9 | 136.8 / 169.9 | 202.5 / 246.5 | 1.99 |
| Vodka | Fold7 | Surface | 17.0 / 20.0 | 131.2 / 195.0 | 198.2 / 266.3 | 2.198 |
| Vodka | REDMAGIC | Original | 42.0 / 49.1 | 177.2 / 210.3 | 248.4 / 322.0 | 1.889 |
| Vodka | REDMAGIC | Original repeat | 43.0 / 49.0 | 189.1 / 222.2 | 259.8 / 321.0 | 1.843 |
| Vodka | REDMAGIC | Surface | 20.0 / 23.0 | 136.1 / 190.1 | 204.8 / 260.3 | 2.146 |
| Vodka | REDMAGIC | Surface repeat | 19.0 / 24.0 | 163.7 / 203.5 | 247.5 / 311.4 | 2.0 |

One additional optimized PengVIn REDMAGIC attempt (`cam-r-after2`) disconnected. Its log ends with a completed encode and no upload acknowledgement. The PC stopped receiving bytes, the visible timestamp froze and the socket disappeared. The cause remains unknown. It is excluded from latency and throughput comparisons because only one timestamp was visible and the final TCP counter was lost. The replacement completed. The first original PengVIn REDMAGIC run also had a long stall, retained in the table.

An initial Vodka launch lost its graphics context before sharing began. A fresh launch was used for the measurements. These short observations do not isolate game rendering overhead or estimate battery use.

### What changed

Across the 12 completed runs, all 3,841 distinct accepted timestamps matched codec inputs and outputs. The following medians pool those first observations within each game, handset and version. Frame age instead includes repeated observations. Each REDMAGIC cell pools two runs. Each Fold7 cell uses one run.

| Game | Handset | Encode to display, old → new | Frame age, old → new |
| --- | --- | ---: | ---: |
| PengVIn | REDMAGIC | 127.9 → 93.2 ms | 203.7 → 165.2 ms |
| Vodka | REDMAGIC | 184.6 → 147.7 ms | 254.1 → 227.3 ms |
| PengVIn | Fold7 | 90.9 → 85.4 ms | 154.6 → 144.9 ms |
| Vodka | Fold7 | 136.8 → 131.2 ms | 202.5 → 198.2 ms |

REDMAGIC's handset-only median encode times fell from 42–69 ms per run to 19–20 ms. Fold7 fell from 26–27 ms to 16–17 ms. The Fold7 cross-device differences are small relative to timing uncertainty. Its Vodka p95 frame age rose from 246.5 to 266.3 ms. Desktop frame times also varied across runs. On the optimized REDMAGIC Vodka repeat the oldest frame reached 1,715 ms, so long pauses remain possible.

Received traffic ranged from 1.84 to 2.25 Mbit/s. Some optimized runs used more bandwidth and delivered more distinct pictures. There is no claim of improved compression, battery use or picture quality. The clock probe round trips ranged from 20 to 44.4 ms. Timestamp sampling is selective, especially for the darker PengVIn scene. See the accepted and captured sample counts in the CSV.

Both handsets passed three create/submit/release cycles with the real hardware encoder in the device regression below. This isolated regression runs locally on the handset.

## Repeating the workload

Set `GRID_CAMERA_Y4M` to a local copy of `720p50_parkrun_ter.y4m` (SHA-256 `5a28e2b1e22877d6a8d8301a3e570100dee60c8071e5d2e352ba5cf3a45d848b`). The [test player build](../android/tests/share-grid/build.sh) uses FFmpeg to create 252 silent 480×688 JPEG frames. Without the variable it builds the normal synthetic grid. Use an unused output directory and a dedicated test device.

```bash
GRID_CAMERA_Y4M=/path/to/720p50_parkrun_ter.y4m bash android/tests/share-grid/build.sh /tmp/camera-test
adb install /tmp/camera-test/ShareGrid.apk
adb shell am start -n com.gta6.ifruit.testgrid/.GridActivity
```

Pair over Wi-Fi and select just **iFruit test grid** from Android's one-app sharing prompt. Capture the in-game tile after the hardware encoder starts. Decode the 32 black/white cells from left to right as Android elapsed milliseconds, most significant bit first. The player reproduces the visible clock workload. Measuring internal stages additionally requires a test-only build with input/output timestamp probes. Never log screen samples in the production app.

For the standalone encoder regression, stop sharing and run the same test APK with the surface option. It submits 30 pictures per session for three sessions on the same worker, including cold-start and release.

```bash
adb shell am start -S -n com.gta6.ifruit.testgrid/.GridActivity --ez surface true
adb logcat -s iFruitGrid:I
```
