# Recover a recording after renaming the original

Android build 46 · local 1.0.0 preview · December 28, 2026

If Camera Pro closes while finishing a video, the MP4 may already be in Movies while the app still has a private draft. If you rename or move that file before opening the app again, you may see **Recording changed** during recovery.

1. Tap **Recover interrupted recording** in Setup, or **Recover** in Camera. Choose **Save clip**.
2. If the app recognizes the completed video, it checks the file and restores **Last clip** without making a duplicate.
3. If **Recording changed** appears, choose **Save new copy** to export the draft to **Movies/iFruit**. The earlier file stays where it is. You may have two playable videos. Choose **Later** if you want to inspect your files first.
4. After saving, use **Last clip** in Camera to review the result. Keep the app installed and its data intact until you finish recovery. Removing app data removes the private draft.

If the problem is a storage permission or unavailable volume, the app may instead show **Couldn’t save clip**. Restore access to Movies and try again. The [Camera Pro guide](camera-pro.md#recovery-and-privacy) covers low space, cancellation and interrupted recordings.

| Fold7 cover | REDMAGIC |
| --- | --- |
| ![Recording changed dialog on Fold7 with Later and Save new copy](images/draft-46-fold7.png) | ![Recording changed dialog on REDMAGIC with Later and Save new copy](images/draft-46-redmagic.png) |

## Why this recovery path exists

We stopped the signed build 45 process after Android made the video public and before the recorder updated its shortcut. We renamed that video while keeping its MediaStore ID. The MP4 decoded, but the app rejected its changed name on recovery. Retrying would check the same name again.

Build 46 still checks ownership, folder and filename before reusing an entry. When any of those checks fails, the user can request a fresh MediaStore entry. The app makes no changes to the mismatched entry. If a new save is interrupted, it tracks the new entry for recovery. The test exercised a changed filename. It did not simulate another owner taking over the row.

## Results

We checked one interrupted save per environment. We chose **Later**, restarted, recovered the draft to a new file, restarted again and played **Last clip** through to Replay. The original MP4 retained its SHA-256 in each case. Each new MP4 had a different file digest but exactly matched its original’s decoded pictures and presentation timestamps.

| Environment | Frames in each file | Last frame time | Longest frame interval |
| --- | ---: | ---: | ---: |
| Fold7 cover | 143 | 4.741178 s | 41.22 ms |
| REDMAGIC | 143 | 4.772956 s | 66.63 ms |
| Signed APK, Android 16 emulator | 29 | 2.251411 s | 91.41 ms |

The [measurements](camera-recovery-46.csv) include SHA-256 for each file and for its complete sequence of decoded YUV420p pictures. The two physical phones received moving Vodka camera footage replayed through the packaged Linux relay on router Wi-Fi at the same time. ADB used Wi-Fi on Fold7 and USB on REDMAGIC, with no port forwarding for either handset. These short recordings exercise recovery. They give no estimate of typical pauses during live gameplay.

On the phones, a separate preview package added a 45-second wait immediately after publication so we could stop just that process. We checked the file owner before renaming and verified the same media ID and file digest afterward. We installed the ordinary preview over the delayed preview before recovery. Both actions measured about 54 dp high on each phone. After testing we removed the four generated videos by verified ownership and digest, removed the preview packages and compared the original package lists, installation paths, versions and movie filenames with their preflight values.

The signed APK ran on a disposable emulator with a moving test marker. A separate instrumentation APK held the worker at publication. Recovery also passed after a real Android refusal to open a shell-owned movie, after injected publication denials, and after stops immediately before or after publication without a rename. The unchanged completed recording kept its digest without creating a second public file. The emulator emitted H.264 decoder warnings during playback. Playback reached Replay, and independent FFmpeg decoding completed with the expected frame counts.

## Signed APK upgrade and storage

The first upgrade and storage emulators failed during setup. We reran them separately. Upgrading from build 45 to 46 kept the saved pairing, Last clip shortcut, playback details and the original 24-frame movie’s SHA-256. A manual recording preserved the deliberate 400 ms gap. A camera change saved 26 frames and backgrounding saved 24. Held volume keys triggered a single action. The recorder rejected untagged pictures.

With 50,323,456 bytes available (about 48 MiB) in the disposable emulator, the recorder stopped and saved 26 frames. Both the screen button and the volume key refused to begin a new clip. Playback reached Replay and there were no pending files. After we freed space, another recording saved 24 frames and the first file retained its digest. No physical phone was filled for this test.

## Repeat the checks

Follow the [emulator setup](camera-pro.md#reproduction) and run the publication test with the signed APK and matching test key. Use the comparison command with two exports of the same draft. A phone recording and an optional PC recording have different sources and can legitimately differ.

```sh
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/camera_emulator.py --publication
python3 scripts/benchmark/clips.py --match-recovery --motion renamed.mp4 recovered.mp4
```

The comparison decodes both files, checks each picture’s SHA-256 and compares presentation times to the microsecond. It fails on a different frame count, picture or timestamp. Pairing the Fold7 original with the REDMAGIC recovery failed at frame one despite identical frame counts. The check does not compare container metadata or how long a player holds the last frame.

Power loss, a media provider crash and handset-specific denial of access to an app-owned movie remain untested.
