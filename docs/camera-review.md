# Compare Camera Pro recordings · Android build 43

For the playback slider and the jump to the longest pause, see [Android build 54](camera-review-54.md).

If a shot freezes on the phone, you may have a smoother copy. If the PC copy misses the start of the shot, you may prefer the original. **Last clip** now lets you check both on your phone.

1. In **Setup**, enable [Also save a copy from the PC](camera-pro.md#save-a-second-video-from-the-pc). The option is off by default.
2. Record a shot and stop within the displayed time limit. Stay in Camera until the second save finishes.
3. Tap **Last clip**. Look for a long frame interval near the part you want to keep. Play each version to check the start, motion and ending. **Close** returns to the comparison and **Done** returns to Camera.
4. Both files remain in **Movies/iFruit**. The comparison only changes which video you watch. It never replaces a recording or deletes either file.

If only one video was saved, tapping **Last clip** plays it directly. Upgrading leaves existing shortcuts alone. The app cannot reconstruct a pair from older filenames. It records the association when a new PC copy begins, after the phone recording has been verified and saved. A later successful single save clears the previous comparison.

For the later build 51 results, see [signed app playback and recovery in both games](camera-signed.md).

## What the numbers mean

The time span runs from the first saved frame to the last. A player may hold the last frame longer. A long interval between frames can make movement look uneven. Two images with different timestamps can still show the same picture, so the numbers alone cannot tell you which shot looks better.

| Fold7 cover · PengVIn replay | REDMAGIC · Vodka replay |
| --- | --- |
| ![Phone interval of 567 ms and PC interval of 33 ms](images/recordings-43-fold7.png) | ![Phone interval of 167 ms and PC interval of 33 ms](images/recordings-43-redmagic.png) |

## Physical phones over router Wi-Fi

Both phones connected at the same time to the packaged Linux relay using pinned pairing. A local fixture replayed previously captured game images at 33,333 microseconds per picture. We used a 50-picture PengVIn loop and a 500-picture Vodka loop. The short PengVIn loop repeats, so use the timings to check the comparison screen, not to judge a whole moving shot. The relay ran its ordinary delivery code. Both phones had empty ADB forward and reverse lists. REDMAGIC used USB for inspection and the Fold7 used wireless ADB.

Each combination ran once. We restarted both preview apps after the PengVIn save and reviewed the Vodka pair directly. Each phone played each file to the Replay prompt. Closing playback returned to the comparison. Independently, FFmpeg decoded all eight files. The displayed frame counts, spans and longest intervals matched the MP4 timestamps within display precision.

| Source | Phone | Phone recording · frames / span / longest interval | PC copy · frames / span / longest interval |
| --- | --- | --- | --- |
| PengVIn | Fold7 | 67 / 5.20 s / 567 ms | 162 / 5.37 s / 33 ms |
| PengVIn | REDMAGIC | 76 / 5.12 s / 467 ms | 158 / 5.23 s / 33 ms |
| Vodka | Fold7 | 176 / 5.83 s / 33 ms | 190 / 6.30 s / 33 ms |
| Vodka | REDMAGIC | 174 / 5.90 s / 167 ms | 190 / 6.30 s / 33 ms |

[Per-file measurements and checksums](camera-review-43.csv) include the intervals over 250 ms. These were separate preview installations on the Fold7 cover and REDMAGIC in portrait. This replay tests recording review. It cannot establish a change in streaming performance or the frequency of stalls in live gameplay.

The test removed only the eight generated handset videos after matching ownership and SHA-256. Both preview apps were uninstalled. The original package paths, versions and lists of iFruit movie filenames matched the preflight checks.

## Reproducing the checks

Use the [Android emulator harness](../android/tests/source_copy_emulator.py) on a machine with the Android 36 x86_64 system image and the dependencies in the [Camera Pro guide](camera-pro.md). The harness creates a temporary emulator and pairs it through the test relay. Its delayed delivery settings apply only to a temporary Go build. ADB reverse is confined to the emulator.

```bash
export IFRUIT_TEST_BUNDLED_APK=1
python3 android/tests/source_copy_emulator.py --tail
python3 android/tests/source_copy_emulator.py --slow
python3 android/tests/source_copy_emulator.py --recover
```

To check your own files independently, run `python3 scripts/benchmark/clips.py --motion phone.mp4 copy.mp4`. The tool decodes locally and checks frame timestamps and the opening keyframe. The `seconds` column includes the final hold. The `motion_pairs` column counts adjacent 32 × 32 thumbnails whose average absolute grayscale difference exceeds three levels. The Vodka recordings had 46 to 50 such changes each, even though both PC copies had 190 frames. A regular frame interval alone cannot establish smooth motion.

## Signed APK on Android 16

- In a delayed delivery check, build 42 saved 35 frames on the phone and 49 in the PC copy. Opening **Last clip** did not offer the phone recording. The build 43 check reached Replay for each version and matched each Details panel to the corresponding file.
- The upgrade check installed build 43 over build 42. The earlier movie kept its SHA-256, shortcut and timing details. The app reconnected with its saved pairing, recorded via the volume button and saved a new original on a camera change.
- With a slow transfer, the next **Skip copy** returned to single-file playback. The previous pair did not appear. Switching the camera during another transfer also preserved the original.
- The [200% text check](images/recordings-43-large.png) found both labelled playback buttons enabled, each with at least 48 dp of visible height. This is an Android 16 emulator check. Screen reader use and physical fold transitions during playback remain untested.
- We force-stopped the app while it was receiving a PC copy. After restart, **Recover** saved the playable prefix. The comparison showed 103 frames over 8.13 s on the phone and 33 frames over 2.56 s in the recovered copy. Both played through. After we deleted just that test copy, the original remained playable with the same SHA-256. The initial emulator process crashed during setup. These results come from an isolated retry.
