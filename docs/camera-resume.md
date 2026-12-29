# Resuming a PC copy · build 55

**Stay in Camera after Stop.** If the extra download breaks while the live camera connection is still open, Android makes one automatic attempt to finish it. No extra setting is necessary. You can still tap **Skip copy**. [Build 56](camera-progress.md) shows which stage the copy has reached. The phone saves and verifies your original before it requests the extra video.

Use [secure Android pairing and PC copy setup](camera-pro.md#save-a-second-video-from-the-pc) with the build 55 app and matching native relay. On either older component the ordinary single download still works. The recording limit stays at 30 seconds, or 60 seconds with the extension enabled.

## What this covers

- A transfer can resume after the relay acknowledges support, including when the connection breaks partway through a picture. A failure during the initial request or before the response headers arrive is outside this check.
- The retry uses the same live viewer, clip and camera route. It cannot continue after the live subscription closes, the camera changes or the relay restarts. A complete Wi-Fi outage can close both connections. Leaving Camera, backgrounding the app or selecting **Skip copy** can also end the transfer.
- A second interruption, invalid picture or insufficient coverage leaves the original in **Movies/iFruit**. If Android closes the app during encoding, see [interrupted recording recovery](camera-pro.md#recover-an-interrupted-recording).
- This protects the optional second file. It cannot remove stalls from the live viewfinder or recover a picture that the game never produced. Compare both versions in [Last clip](camera-review-54.md) before choosing which to keep.

## Live gameplay on December 29, 2026

In [four longer in-game tests](camera-resume-live.md) on PengVIn and Vodka, both phones finished the interrupted PC copies. The originals contained 21 gaps longer than 250 ms. The longest interval in any copy was 95.21 ms. The live view can still pause.

## Controlled replay on December 29, 2026

We replayed a sequence of 300 moving Vodka camera pictures at 25 Hz through an isolated native relay. On each transfer a test-only change ended the HTTPS response halfway through picture 81, after the relay had announced the full length. We compared the final MP4 timestamps with every publication timestamp in the selected sequence, relative to the first. Both phones requested a continuation after 80 complete pictures.

| Phone | Phone recording | Longest phone interval | PC copy | Longest copy interval | Missing samples in copy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fold7 cover | 134 frames, 6.43 s | 360 ms | 161 frames, 6.44 s | 40 ms | 0 |
| REDMAGIC 9 Pro | 161 frames, 6.46 s | 60 ms | 160 frames, 6.40 s | 40 ms | 0 |

All 321 PC timestamps matched to the microsecond. The two long intervals in the Fold7 original were absent in its copy. The copy's interval measurements describe saved pictures, not time spent waiting for the download. The REDMAGIC original was slightly longer than its copy. The two files can have different boundaries.

Each device ran a separate test-signed preview with the same build 55 sources and resources. We verified the installed APK bytes, router Wi-Fi routes and active peers. Fold7 debugging was wireless, REDMAGIC debugging was over USB, and neither had ADB port forwarding or reverse tunnels. This was a controlled replay with a deliberate transfer interruption. We did not disconnect the router or launch either game in this test. For live gameplay measurements before this change see [build 54](camera-seek-54.md).

On the first Fold7 attempt the automation could not read the changing timer. We stopped that recording manually through the preview. It ran past the 30-second limit and saved only a 57.06-second original with 1,235 frames. The repeats reused the verified position of the same button for Stop. All five physical files matched their device hashes, decoded completely with FFmpeg and showed motion. After removing only the verified test videos and preview packages, the package paths and movie lists matched their starting inventories.

### Compatibility and failure tests

- The signed build 55 APK on an Android 16 emulator received seven complete pictures and half of picture eight. It resumed from picture eight. All 35 saved timestamps followed the expected 80 ms sequence. Both videos played and showed their own timing details. A separate slow transfer covered **Skip copy**, a temporary loss of controls, a route change and automatic camera exit.
- On disposable emulators, build 55 with the relay from commit `409e59f` saved 35 phone frames and 34 PC frames. Signed build 54 with the new relay saved 34 frames in each file. These runs exercised normal transfers across versions.
- The packaged Linux relay served a 48-picture synthetic sequence. The test client closed its own connection during picture eight. The remaining 41 framed pictures matched byte for byte. A second continuation was rejected. This test exercises the unmodified binary independently of the injected short response. Native Windows was not exercised.
- The Java test cuts the body at every byte boundary of a three-picture example. It checks for repeated timestamps, missing pictures, invalid lengths, insufficient coverage and a second loss. The Go race tests cover expiry, route changes, detach, cancellation, a blocked writer and the two-slot limit.

## Transfer lifetime

The [relay](../pengvin/ifruit-companion/native/camera_resume.go) and [Android reader](../android/src/com/gta6/ifruit/SourceCopy.java) negotiate support on the existing paired finish request. Both must acknowledge `X-iFruit-Clip-Resume: ready`. The PC keeps only the fixed selection made at Stop, with the existing 24 MiB per-recording limit. The retry supplies the number of complete pictures. The reply must echo that offset and supply the remaining count. Android drops the partial JPEG, preserves the encoder and time base, and continues the original validation and byte budget.

The retry does not extend the one-minute transfer deadline. Acknowledged transfers use the existing cancel request to release the selection after success or cancellation. The relay also releases it after the retry, on a change of route, on disconnect or at expiry. If a write is still blocked, its slot stays charged until the writer exits.

## Repeat locally

Use the [Android emulator prerequisites](camera-pro.md#reproduction) and an isolated test port. The emulator fixture uses loopback. The physical Wi-Fi results above are separate. From the repository root, after building the packages, run the following one at a time.

```sh
bash android/tests/transport/run.sh
(cd pengvin/ifruit-companion/native && go test -race -run CameraCopy -count=4 .)
python3 scripts/test-native.py --packaged
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py --resume
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py --slow
```
