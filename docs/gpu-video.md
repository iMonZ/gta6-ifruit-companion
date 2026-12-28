# GPU scaling for the Android tile

## Capture path

The projection service still asks for consent once per session. When hardware H.264 is enabled and negotiated, the virtual display feeds a SurfaceTexture. On its worker thread the service latches the newest external texture, applies the producer transform, fits it into the 512 × 1024 game canvas and pads with black. For sufficiently large screens the virtual display supplies twice the fitted width and height for filtered downscaling. Smaller screens use the fitted dimensions directly.

Two GPU textures hold successive fitted images. A shader compares all pixels and discards equal samples. The worker waits for a single GLES query result to decide whether to send. During motion, changed pictures go straight from the fitted texture to the MediaCodec surface. The comparison still synchronizes with the GPU, but the normal AVC path avoids CPU pixel packing, bitmap drawing and texture re-upload. A frame callback can wake a waiting capture when the next picture arrives. The motion rate limit and slower static checks remain in effect.

The app reads back a full image when it needs a JPEG, including startup, settling after motion or codec fallback. A session without AVC uses ImageReader from the start. If GPU capture initialization or frame acquisition fails, the service can use the existing virtual display with ImageReader and bitmap staging. It also reuses the display when capture dimensions change.

## In-game comparison

We replayed the same [timestamped Parkrun footage](camera-latency.md) at 25 fps on the Fold7 and REDMAGIC. This measures Android screen sharing from a repeatable moving source. The physical camera and touch input were outside the test. Each game stayed open in its own private 1920 × 1080 session for four one-minute windows. Vodka used Proton with single-queue VKD3D and direct D3D12 presentation.

Both paths used the Qualcomm hardware AVC encoder. A lab preview selected either the previous ImageReader and bitmap path (CPU) or direct projection (GPU) at session start. The sender probe read 32 bitmap pixels or one GPU scanline to identify replay timestamps. That extra GPU readback can add synchronization cost and is absent from the release. The test alternated phones and reversed each phone's path order between games.

Both endpoints used the router over Wi-Fi. We checked the phone route, relay peer and empty ADB forward and reverse lists. REDMAGIC used USB for instrumentation. Fold7 used wireless ADB with buffered timing logs. The desktop recorder retained timestamps and contrast in RAM. We paused the local language model to reduce memory pressure.

## Timing

Values are median / p95 in milliseconds. The replay timestamp starts in the test player. The pump starts when the sharing worker checks the newest picture. The encoder interval starts just before submission to the codec surface. These phone-side statistics use one completed sample per distinct timestamp also observed in the game. Each interval has its own percentiles.

| Game | Phone | Path | Replay to pump | Pump to encoder | Replay to encoder | Encode | Replay to encoded output |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | CPU | 49 / 65 | 6 / 10 | 56 / 72 | 16 / 20 | 71 / 89 |
| PengVIn | REDMAGIC | CPU | 57 / 78 | 10 / 17 | 68 / 90 | 18 / 22 | 87 / 108 |
| PengVIn | Fold7 | GPU | 20 / 22 | 3 / 3 | 23 / 25 | 11 / 12 | 33 / 35 |
| PengVIn | REDMAGIC | GPU | 38 / 51 | 4 / 5 | 42 / 55 | 17 / 21 | 60 / 73 |
| Vodka | Fold7 | CPU | 65 / 82 | 6 / 10 | 71 / 88 | 16 / 19 | 87 / 104 |
| Vodka | REDMAGIC | CPU | 56 / 76 | 10 / 17 | 67 / 88 | 18 / 22 | 86 / 107 |
| Vodka | Fold7 | GPU | 12 / 14 | 3 / 3 | 14 / 16 | 10 / 12 | 25 / 27 |
| Vodka | REDMAGIC | GPU | 38 / 51 | 4 / 5 | 41 / 54 | 17 / 21 | 59 / 73 |

Frame age counts repeated observations of the same picture. Output to visible uses the first matching desktop capture per timestamp. The test estimates visibility at the compositor, before physical scanout. Matching coverage, capture cadence and asymmetric phone clock probes can shift these estimates. Desktop frame times come from the game HUD or window title. Bandwidth includes inbound TLS bytes and UDP payload.

| Game | Phone | Path | Auto used | Output to visible | Frame age | Worst age | Matched | Desktop median | Mbit/s |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | CPU | Mixed | 54 / 76 | 138 / 175 | 255 | 88.38% | 15.2 | 2.183 |
| PengVIn | REDMAGIC | CPU | UDP | 54 / 74 | 153 / 192 | 243 | 99.85% | 15.2 | 2.249 |
| PengVIn | Fold7 | GPU | UDP | 48 / 68 | 90 / 116 | 184 | 95.96% | 15.9 | 1.94 |
| PengVIn | REDMAGIC | GPU | UDP | 55 / 75 | 125 / 161 | 568 | 99.96% | 15.1 | 2.103 |
| Vodka | Fold7 | CPU | UDP | 79 / 99 | 179 / 216 | 261 | 97.65% | 24.0 | 2.154 |
| Vodka | REDMAGIC | CPU | Mixed | 76 / 96 | 175 / 225 | 813 | 97.45% | 23.8 | 2.159 |
| Vodka | Fold7 | GPU | UDP | 73 / 94 | 107 / 135 | 377 | 98.78% | 23.9 | 1.939 |
| Vodka | REDMAGIC | GPU | UDP | 77 / 96 | 146 / 181 | 242 | 99.79% | 24.05 | 2.069 |

Available RAM stayed at or above 11.7 GiB. Linux recorded 112–299 ms of system-wide full memory pressure per minute-long window. Swap traffic continued.

## Interpretation

- Median replay to encoder input fell by 33 ms on Fold7 in PengVIn, 57 ms on Fold7 in Vodka and 26 ms on REDMAGIC in both games. The median work between pump entry and encoder submission fell by 3 ms on Fold7 and 6 ms on REDMAGIC. Most of the observed gain preceded pump entry. That interval also includes Android composition, producer buffering and scheduling. The comparison changes the whole capture path and cannot isolate the shader's contribution.
- REDMAGIC still spent about 38 ms reaching the pump and 17 ms encoding. Its median time from encoded output to visibility was nearly unchanged within each game. Vodka took around 22 ms longer than PengVIn for that stage. Median desktop frame time increased from 15.2 to 15.9 ms on PengVIn with Fold7. The other desktop changes were within 0.25 ms.
- Auto used both UDP and TCP on the PengVIn Fold7 and Vodka REDMAGIC baselines. The latter included a 626 ms TCP body gap and an 813 ms maximum age. The corrected analysis excludes gaps spanning receipts on the other transport from per-transport spacing. Frame ages include the entire switch. The other six windows used UDP throughout.
- The faster capture path did not eliminate freezes. On PengVIn with REDMAGIC a 131 ms arrival gap included three sender writes, followed by a burst of three pictures within 10 ms. The run had nine refresh replies and age peaked at 568 ms. On Vodka with Fold7 the GPU run included a 208 ms arrival gap, a sequence discontinuity and a 377 ms maximum age. Neither gap identifies a specific failing radio or driver.
- Each combination had one window. These results support using direct projection on these phones. Differences in transport, losses, matching coverage and playback phase limit comparisons of overall latency. The runs do not measure battery use or establish a long-run change in worst-case latency.

[Phone timings](gpu-090-capture.csv) · [Frame age and bandwidth](gpu-090-wifi.csv) · [Receiver and pressure](gpu-090-receiver.csv) · [Stalls](gpu-090-events.csv) · [Vodka presentation](gpu-090-presentation.csv) · [Reproduction](../scripts/benchmark/README.md#android-projection-comparison)
