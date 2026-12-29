# Camera Pro with the packaged game relays

Both local 1.0.0 plugins started their own relay and delivered playable recordings to both phones over router Wi-Fi. **All eight recordings had pauses.** The desktop kept publishing camera pictures during every long gap. The other phone recorded at least one of those pictures in 45 of 51 gaps.

For an important take, start with one viewer and review a short pan first. Keep the [shared target](camera-pro.md#two-phones-on-the-same-wi-fi) optional. Both games received the opt-in setting, but neither host log exposed the relay’s sharing counters. This run cannot tell us when sharing activated or how much it helped. A [follow-up with desktop diagnostics](camera-decisions.md) confirmed activation and traced missing pictures in eight new recordings. See the [separate controlled comparison](camera-share-live.md) for that question.

## What the phones saved

| Game | Recorder | Frames | Saved fps | Gaps over 250 ms | Worst gap | Gaps with an intermediate picture on the other phone |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 939 | 21.28 | 9 | 482 ms | 8 |
| PengVIn | REDMAGIC | 951 | 21.57 | 9 | 490 ms | 7 |
| Vodka | Fold7 | 623 | 14.13 | 16 | 485 ms | 14 |
| Vodka | REDMAGIC | 617 | 13.98 | 17 | 454 ms | 16 |

Each row combines two clips lasting about 22 seconds each. Saved fps uses the total frame count divided by the combined movie duration. Time beyond the first 250 ms of each hold accounted for 1.71% of the recorded duration on PengVIn and 3.26% on Vodka. The games ran in different scenes and at different times. These figures describe the files from this session. They do not establish a performance difference between relay implementations.

### Where the gaps occurred

A local observer sampled the same camera route. The longest interval between observed publications was under 70 ms on PengVIn and under 48 ms on Vodka. During each long playback gap the observer saw 5–13 intermediate pictures on PengVIn or 10–20 on Vodka. Both handset queues covered both endpoints of every such gap. The second handset saved an intermediate picture in 15 of 18 PengVIn gaps and 30 of 33 Vodka gaps.

This rules out a complete interruption of camera publication for those intervals. It leaves several possible contributors, including relay frame selection, socket backpressure, radio delays and handset handling. A saved intermediate picture can arrive late. The comparison uses the common publication timeline and says nothing about simultaneous display time. It counts gaps per clip, so the same incident can affect both rows.

## How we checked the packages

- On Linux the isolated PengVIn 0.3.3 build reported commit `921253f5` with local changes. The plugin matched the archive member. The SDK launched the managed helper, whose running executable matched the packaged Linux relay byte for byte. Its listeners closed and its staged executable disappeared on game exit.
- Stock Vodka ran under Proton Experimental with VISE 0.9.8. The VISE log and process mappings identified the ASI, and its file matched the ZIP member. The ASI [starts the Go relay in process](../pengvin/ifruit-companion/native/plugin_windows.go). Its listeners closed when the test game stopped. The first test harness launch stopped before game startup due to a working directory error. All Vodka data came from the corrected launch.
- Both runs used `IFRUIT_CAMERA_SHARE=1` with ordinary pacing enabled. We checked the managed helper environment on PengVIn and the game environment on Vodka. Each preview paired using a fresh secure QR link. The desktop observer used HTTP locally. Both phones used the HTTPS listener over WLAN, with wireless debugging on Fold7 and USB debugging on REDMAGIC. The PC remained on the router. No ADB forwarding or reverse mappings were present.
- In each game the phones took turns driving the actual game camera with recorded motion and scripted pans. The other phone replayed the same sample schedule with zero movement. All 743 Fold7 or 796 REDMAGIC callbacks were accounted for in each replay. Only the driver sent camera commands. The clips show the game viewfinder. This exercise does not measure live gyro response, Android-to-game mirroring or touch-to-display latency.
- The eight MP4 transfers matched handset SHA-256 hashes. FFmpeg decoded all 3,130 frames of silent 512 × 512 H.264 video. Each file contained an opening preview and one frame per queue sample, with no reported overflows. All 3,122 timed samples matched an observed publication on the same route. Maximum absolute timestamp error was 92 µs against a 100 µs tolerance. Optical flow tracked movement in every pan. Four tracking steps lacked enough detail.
- We restored both private profiles, checked 108 live save hashes, removed the hash-checked preview apps and their eight verified test movies, and compared the original handset package paths and movie lists. The local model service resumed and passed its health check.

### Build identifiers

SHA-256 prefixes distinguish the local artifacts. The Android app was a temporary instrumented preview. Signed Android release behavior, native Windows, other runners and long sessions need separate qualification.

| Artifact | SHA-256 prefix |
| --- | --- |
| PengVIn executable | `ec01895e575d5a5e` |
| PengVIn archive | `c5e17af3e9c05c87` |
| Linux relay | `7a567c4d29d78c0f` |
| Vodka executable | `15df4824b8451fc7` |
| VISE ZIP | `d709c3879fe10279` |
| Motion preview APK | `ac7893f318b31d7a` |

[Per-clip measurements](camera-embedded.csv) · [Relative traces](camera-embedded.json.gz) · [Reproduce the analysis](../scripts/benchmark/README.md#packaged-camera-relays)
