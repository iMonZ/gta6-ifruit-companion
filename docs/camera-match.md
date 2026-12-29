# Review the same moment in the PC copy

In Android build 61, open **Camera → Last clip** after saving [both versions](camera-pro.md#save-a-second-video-from-the-pc). If the phone held a frame longer than 250 ms, look below the PC copy’s timing. **Review phone gap in PC copy** starts playback up to one second before the corresponding moment in the PC video. Close the player to compare the original. The regular playback buttons still start at the beginning.

| Comparison | Scrolled to the shortcut with 200% text |
| --- | --- |
| ![The phone has an 800 ms gap. The PC copy includes nine frames during that time.](images/compare-61.png) | ![The frame count and two-line Review phone gap in PC copy button at 200% text size](images/compare-61-large.png) |

A frame count alone cannot establish whether the scene changed. Watch both versions before deciding which to keep. The shortcut plays a separate file. It leaves the original and live stream unchanged.

## Pausing playback

In build 61 the paused image could be ahead of the clock. A test showed the PC picture from 2.16 seconds while the clock still read 0:01. The player had kept the last quarter-second update. Build 62 reads the player position again when you pause or open **Details**. The clock displays whole seconds. When you drag the slider, it follows your finger.

## How the app matches the videos

The first frame on the phone is a snapshot of the live preview. The PC copy starts with the first picture the relay returns. Using the same player time in both files can miss the scene.

1. While recording with PC copies enabled, the app keeps a small list of encoder input times and the corresponding game publication timestamps. The same 32 KiB of array storage serves both tracks. The index holds up to 2,048 samples per track. Exceeding it disables the shortcut and leaves recording available.
2. The app checks each saved MP4 sample against the input times within 1 ms and checks the count. It locates the longest phone interval in the saved track, choosing the first in a tie. Both ends must have known publication timestamps.
3. The PC video must span both endpoints and contain at least one picture strictly between them. The count excludes both endpoints. The app subtracts the first PC publication time from the start of the phone gap to locate the scene. It saves only the resulting position and count with the pair’s existing shortcuts.
4. The app leaves the button out if the match is uncertain. Examples include an opening gap at the untimed snapshot, a changed clock, a short copy, a recovered draft without its live index or an older recording. [Review gap](camera-review-54.md) still uses the selected file’s own timing.

## What the tests showed

### Physical phones on router Wi-Fi

We replayed the [300 archived Vodka pictures](camera-class.md) at 25 pictures per second to the two phones through a test relay. It stopped forwarding live pictures for 1.20 seconds after adding them to the PC buffer. Each connection had its own clock. Both phones used separate preview packages verified against the executable and resources of the signed build. The desktop and phones used Wi-Fi. Test control used wireless ADB for the Fold7 and USB for REDMAGIC, without forwarding or reverse mappings on either phone.

| Handset | Original / PC frames | Phone gap (s) | Corresponding PC interval (s) | Pictures inside | Paused clock |
| --- | ---: | ---: | ---: | ---: | ---: |
| Galaxy Z Fold7 | 351 / 419 | 8.524–9.764 | 8.480–9.720 | 30 | 0:08 |
| REDMAGIC 9 Pro | 347 / 421 | 9.075–10.315 | 8.680–9.920 | 30 | 0:08 |

Both shortcuts opened the PC player. We paused it soon after opening and checked the whole-second clock. We verified the four file hashes after transfer and decoded every picture. Each PC copy had 40 ms intervals. Each original had three intervals over 250 ms. Only the longest on each phone was the intended interruption.

The independent [picture comparison](../scripts/benchmark/clip_offset.py) matched 274 distinct pairs on the Fold7 and 262 on REDMAGIC. The median offsets were 44.39 and 395.37 ms. We also matched the four seconds of decoded pictures immediately before and after each gap separately. Both boundaries agreed with the count on each screen. This replay tests navigation through recordings. It cannot identify a Wi-Fi bottleneck or predict frame delivery during gameplay.

### Disposable Android 16 emulator

The signed build recorded a moving yellow marker. A gap from 2.853 to 3.653 seconds in the phone file matched 2.800 to 3.600 seconds in the PC copy. Nine distinct intermediate marker positions were present. The control opened the PC player and pausing shortly afterward showed 0:02. At 200% font size all three buttons were reachable by scrolling with at least 48 dp of visible height.

After an interrupted transfer, a recovered 1.28-second PC copy ended before the 8.37-second original’s longest gap. The shortcut was absent. Both files played independently. Removing only the copy in the test emulator left the original playable.

## Repeat the checks

Follow the [Android test setup](../android/README.md#tests). Use the matching pinned APK from this checkout. Run one emulator at a time.

```bash
bash android/tests/run.sh
export IFRUIT_TEST_BUNDLED_APK=1
python3 android/tests/source_copy_emulator.py --tail
python3 android/tests/source_copy_emulator.py --recover
```
