# Camera Pro PC copies in build 35

[How to record](camera-pro.md#save-a-second-video-from-the-pc) · [Per-file measurements](camera-budget.csv) · [Earlier in-game tests](camera-source.md) · [Build 36 live follow-up](camera-transfers.md)

Build 34 could lose the entire second video before its 30-second limit. Both phones reproduced this with about 29 seconds of detailed PengVIn pictures. Updating just the PC relay recovered both copies. The original phone recording saved in every trial.

## What changed

- The relay keeps up to 24 MiB of multipart pictures per recording. It allows two active recordings or transfers combined. Those limits cover retained picture data, not total process memory.
- When another picture would exceed the byte or frame limit, the relay keeps the first and incoming pictures. It removes an interior picture where joining the two adjacent intervals makes the smallest gap. It repeats this as necessary. The relay neither recompresses the pictures nor changes their publication times. A long recording can trade detail in motion for coverage. A pause in the game stays a pause.
- Build 35 on Android can request 60 seconds. The app requires an explicit 60-second acknowledgement. Missing acknowledgement gives 30 seconds, as does leaving the extension off. The caps are 910 and 1,810 pictures respectively. Unclaimed recordings expire after a further five seconds. A download has a separate one-minute deadline.
- Android checks elapsed time when the player taps Stop. A stale first picture can put the source span just beyond the window. The app then requests the last window of source time, rejecting a trim larger than 10% of the original span. The returned pictures must cover at least 90% of the requested interval and at least 250 ms. The player can keep recording on the phone beyond the copy limit.

## Wi-Fi replay

Two physical phones ran together on Android 17. The Fold7 used wireless ADB and the REDMAGIC 9 Pro used USB for test control. The video used the packaged relay's pinned Android connection on the router LAN. Both handsets and the desktop used Wi-Fi. Checks included routes, connected peers and empty ADB forward and reverse lists. The preview package used the same Android sources and resources as the corresponding build with a separate identity and debug signature.

A local fixture looped game JPEGs from an earlier moving-camera study. It replaced the camera route and publication time, serving a frame every 33,333 µs. The PengVIn loop used pictures 146–195 (zero-based), averaging 29,808 bytes. Vodka used the first 500 pictures, averaging 11,090 bytes. These are controlled recording tests. They do not measure current game speed, touch latency, live Wi-Fi stalls or the effects of physically moving a phone.

### Near the default limit

The first attempt (P1) ran over 31 seconds. It produced originals only, so we excluded it from the comparison. Subsequent tests scheduled Stop on each handset, checking the foreground app before both taps. P2 and P3 both waited 28.85 seconds between input commands. The measured brackets around the commands were 28.95–29.05 seconds.

- **P2, both ends on build 34** — Both originals saved. Neither PC copy appeared.
- **P3, relay upgraded to build 35** — Both build 34 phones saved a second movie with 815 pictures each. The longest gap fell from 1,233 to 67 ms on the Fold7 and from 967 to 67 ms on the REDMAGIC when comparing each original with its own copy.
- A separate regression using 30,000-byte multipart pictures at 33,333 µs intervals reproduced the old buffer loss on picture index 838, about 27.9 seconds in. Build 35 kept the first and last pictures across the same input without exceeding the cap. We did not trace the precise eviction point in the physical trials.

### Extended recordings

P4 and V1 used build 35 on both ends with the extension enabled. The input commands bracketed 59.20–59.28 seconds. Each row compares files saved from a single recording. A gap is the difference between adjacent presentation timestamps.

| Replay | Phone | Original → copy fps | Gaps over 250 ms | Longest gap in ms | Copy duration | Copy appeared after Stop |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 13.35 → 14.23 | 30 → 0 | 700 → 133 | 58.40 s | 7.04 s |
| PengVIn | REDMAGIC | 13.69 → 13.99 | 26 → 0 | 867 → 133 | 59.20 s | 12.72 s |
| Vodka | Fold7 | 27.90 → 30.00 | 6 → 0 | 567 → 33 | 59.10 s | 12.48 s |
| Vodka | REDMAGIC | 28.34 → 30.00 | 6 → 0 | 633 → 33 | 59.07 s | 12.66 s |

The larger PengVIn pictures left room for about 14 fps. The smaller Vodka pictures fit at 30 fps. The loop contains stretches with little change, so 30 fps does not imply 30 distinct views every second. With only one simultaneous pair per scenario, these results cannot predict a typical player’s frame rate or transfer time.

### Interruption and compatibility

- **P5** — After a 26-second recording, both originals were present and both private second drafts were active. The test relay stopped about 1.4 seconds after Stop. After ten seconds, both originals remained, neither phone had published a second file and both private drafts were gone.
- **V2 and V3** — With the extension still selected on the build 35 phones, switching back to the build 34 relay produced two files per phone at 8.5 seconds and one original per phone at 32 seconds. The saved pairing still worked after the upgrades and relay restarts.

### Verification

All 24 files matched their handset SHA-256 and decoded completely. They held 17,651 pictures over 854.81 seconds. Each had one silent 512 × 512 H.264 track, an opening keyframe, strictly increasing timestamps starting at zero and at least 38 changed thumbnail pairs. The CSV reports first file detection in seconds after both Stop commands returned. Polling was roughly once a second, so the displayed precision is for auditing. The interruption trial used a different polling sequence and omits this timing.

- Check saved footage with `python3 scripts/benchmark/clips.py --motion original.mp4 copy.mp4`. The motion count uses adjacent 32 × 32 grayscale thumbnails with a mean absolute difference greater than three levels.
- Run `go test -race -run CameraCopy -count=3 .` from `pengvin/ifruit-companion/native` for byte, frame, time, cancellation, viewer, route and queue checks. The uneven input test requires several removals to fit one large picture while preserving the boundaries of an existing pause.
- Run `bash scripts/check.sh` for the JVM transport tests and other regressions. The transport tests cover invalid acknowledgements and a 1,500-picture movie that only fits the extended frame count.
- With a disposable Android emulator, run `IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py --long`. In this test the signed APK produced an original and copy with 403 frames each, 32.16 seconds of motion and 12 distinct marker positions. Leaving the camera mid-recording produced one playable original. The emulator uses a loopback relay and an ADB reverse tunnel. The physical tests ran separately.
- Repeat with `--slow` in place of `--long` to add 180 ms per picture to the test relay. **Skip copy** left one 39-frame movie with its original hash intact. Both options started off and the extension was hidden until PC copies were enabled.
