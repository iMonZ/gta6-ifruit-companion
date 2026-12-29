# Find a pause in a recording · Android build 54

Open **Last clip** in Camera. Choose the phone recording or the PC copy if both are available.

- Drag **Playback position** to move through the video. Pause first to inspect a frame. If the movie was playing when you started dragging, it resumes when you let go.
- **Review gap** appears when a saved frame interval exceeds 250 ms. Tap it to play from one second before the longest interval, or from the start if it happens in the first second. Equal intervals use the earliest occurrence.
- The button shows the start of that interval in minutes, seconds and tenths of a second, rounded down. **Details** pauses playback and shows the measurement to hundredths of a second. Use **Close** to return to the comparison.
- You can seek through older videos. Recordings saved before build 54 lack the separate jump position. The app leaves their files and shortcuts alone.

## Why the two versions can look different

In this emulator example the phone missed pictures for 800 ms. The PC copy included them and continued for another 1.14 seconds after the phone's final picture. The source may start and stop at different points in the two files. Check the pictures before choosing which one to keep.

| Phone recording · 50 frames | PC copy · 73 frames |
| --- | --- |
| ![Playback position and Review gap at 0:02.6 on the phone version](images/review-gap-54.png) | ![PC copy with a playback slider and no long frame gap](images/review-copy-54.png) |

Android gets the position from the MP4 track during the existing verification step. A new phone recording clears the previous pair. When a PC copy starts, its draft keeps the original's position along with the original's shortcut. Publishing the copy saves both positions together. Playback uses the selected file's position. A position outside the current duration is ignored.

This is a navigation aid. It does not repair footage, measure display latency or tell whether the image changed between timestamps. Editing a movie in another app may invalidate a saved position. The decoder chooses a frame near the requested time.

## Physical phones over router Wi-Fi

On December 29, 2026, each phone ran a separate preview compiled from the same Android sources and resources with a separate package name and test signature. We checked the installed APK bytes and used the packaged Linux relay with encrypted Android pairing, one viewer at a time. The desktop replayed 300 Vodka images at 25 Hz. The fixture withheld pictures for 900 ms about three seconds after Record while advancing the source clock. We used wireless debugging on Fold7 and USB on REDMAGIC. There was no ADB port forwarding for these tests.

| Handset | Decoded frames | Duration | Gap start | Longest interval | Button |
| --- | ---: | ---: | ---: | ---: | --- |
| Fold7 cover | 156 | 7.125 s | 3.005 s | 920 ms | 0:03.0 |
| REDMAGIC 9 Pro | 154 | 7.095 s | 2.974 s | 960 ms | 0:02.9 |

Both movies showed one interval over 250 ms. We checked each export against its handset SHA-256, decoded every frame with FFmpeg and checked motion. On both phones we selected **Review gap**, paused with the counter showing 0:02, moved to 0:06 while paused, resumed and reached **Replay** at 0:00. We verified test ownership and hashes before removing both preview recordings and temporary apps. The initial and final app and movie inventories matched.

These tests used recorded game imagery. They did not exercise a live game, physical camera movement, the open Fold7 screen, or an upgrade of either daily-use app. See the [live gameplay follow-up](camera-seek-54.md) for direct comparisons between the displayed picture and the saved video.

## Signed app and recovery

A disposable Android 16 emulator installed the signed APK served by the native relay. The fixture supplied a moving colored marker and timed camera frames. The emulator used loopback forwarding only for this fixture. We checked the saved MP4s with FFprobe and FFmpeg and checked playback against visible image bands inside the player's actual bounds.

- **Fresh install.** We jumped to the lead-in for the gap at 2.869 seconds, paused at 0:02, dragged back to 0:00 and checked that the paused player showed a different picture. Playback resumed and returned to Replay. The volume button, camera switch and background save checks also passed.
- **Upgrade from build 53.** Pairing, the previous movie's bytes, its shortcut and details survived. The old movie played with the slider and no inferred gap. The new phone recording retained the intentional 400 ms interval after a delayed burst. We exercised the jump, Pause, seek and resume controls.
- **Two completed versions.** The test relay withheld an interior section of the live feed and the final 1.2 seconds. The original’s longest interval began at 2.699944 seconds, so the button read 0:02.6. The PC copy had no interval over 80 ms and no gap button. We checked both movies' displayed details against their own packet times. The comparison buttons were accessible at 200% text size. We did not test TalkBack speech.
- **Interrupted download.** The fixture paused late in the source sequence. We stopped the app during the subsequent download, restarted and recovered the partial PC copy. Only the 95-frame phone recording offered the jump for its 800 ms interval near 5.91 seconds. The recovered copy contained 33 frames over 2.56 seconds with 80 ms spacing. Deleting this test copy left the original playable and its hash unchanged.

An initial emulator trial produced one 89.933 ms interval between regular 80 ms steps in the separate route-change movie. The timing assertion rejected it. A synthetic queue test reproduced that pattern by skipping a source frame and correcting a 70.067 ms timing lead. We lack the first trial's input trace, so that explanation remains a possibility. Both the signed upgrade and fresh installation passed the original cadence check on rerun. A separate early playback check sampled the moving yellow marker where it expected blue. The current test checks both color bands away from the moving marker using the actual player bounds.

### Repeat the checks

Follow the [emulator prerequisites](camera-pro.md#reproduction). Point `BUILD_53_APK` at the earlier signed APK to check the update. A run without `IFRUIT_UPGRADE_FROM` exercises a fresh installation. Each invocation creates its own temporary device. Wait for the previous emulator to leave `adb devices` before reusing its port.

```sh
export IFRUIT_TEST_BUNDLED_APK=1
IFRUIT_UPGRADE_FROM="$BUILD_53_APK" python3 android/tests/camera_emulator.py
python3 android/tests/source_copy_emulator.py --tail
python3 android/tests/source_copy_emulator.py --recover
```
