# Camera Pro copy progress · Android build 56

Turn on [Also save a copy from the PC](camera-pro.md#save-a-second-video-from-the-pc) in Setup. The phone shows the PC limit above the red **Stop** button. The timer on the button shows how long you have recorded.

| What the phone shows | What to do |
| --- | --- |
| Checking PC copy… | Wait for confirmation from the PC. |
| PC copy · 28 s left | Stop before the countdown expires to request a second movie. The PC confirms a 30 or 60 second limit. |
| Phone only · PC unavailable | Keep recording on your phone. Check secure pairing and the native relay before the next take. |
| Phone only · PC limit reached | The original keeps recording. Stop when you’re ready to save it. [Build 58](long-recording.md) confirms the save after you tap Stop. |
| Original saved | Stay in Camera for the PC copy. **Skip copy** cancels the extra transfer and keeps the original. |
| Reconnecting to PC… | Keep Camera open. The phone makes [one retry](camera-resume.md) while the live camera connection is available. |
| PC copy resumed | Watch the percentage continue from the last complete picture. |
| Saving PC copy… | The pictures arrived. Wait for Android to finish saving, then compare both videos in [Last clip](camera-review-54.md). |

The percentage counts validated pictures in the second movie. A half-read picture contributes nothing until it passes the checks. The percentage rounds down, so two successive pictures can show the same number. An interrupted transfer can spend time reconnecting without any change in the count. The percentage cannot predict how long encoding and saving will take. Short transfers may finish between display updates.

The status sits above the controls and leaves the recording button in place. The app requests spoken announcements for the recording limit, expiry and retry without announcing every percentage. A person using TalkBack has yet to verify the spoken experience.

## What we checked on December 29, 2026

On an Android 16 emulator at 200% text, an earlier build 56 popup covered the recording indicator and timer. The updated app keeps the notice above the button. **Stop** stayed visible at two seconds and at 32 seconds, when the notice read **Phone only · PC limit reached**. We tapped its original position to stop. The phone saved a single 32.73-second movie with 410 frames, which decoded completely. With the 60-second extension on, the counter still showed 29 seconds left at 31 seconds of recording. That take produced a 408-frame original and a 407-frame PC copy. Both exceeded 32 seconds.

An in-place signed upgrade from build 55 preserved pairing, Last clip, its details and the movie bytes. The emulator also exercised a held volume key, a camera change and background saving.

The signed emulator test cut picture eight in half. After seven complete pictures and two more on the retry, Android showed 24% (9 of 37). We checked the control bounds, button label and accessible description during reconnection and resumed progress. Both movies played and all 37 copy timestamps matched. In a separate delayed transfer, we tapped **Skip copy** at 13%. The original remained byte-for-byte identical and played. A change of camera during a later download also preserved the original. The player logged decoder warnings during these runs. We verified the files by independent decoding and sampled playback checks. Those checks could miss a short visual glitch.

After a force-stop during the second save, Android recovered a 17-frame draft lasting 1.28 seconds. The 97-frame original kept its checksum and ran for 8.40 seconds. We played both, checked the timing shown for each and deleted only the recovered test copy. The original still played.

Early emulator runs timed out under memory pressure and one playback check ended early. We repeated the affected tests with the local language model paused and restored the service afterward.

[Handset file measurements and hashes](camera-progress.csv)

For physical checks we used Wi-Fi on both phones and the PC, checked the connected peers and ruled out ADB forwarding and reverse tunnels on each phone. Debugging used Wi-Fi on Fold7 and USB on REDMAGIC. The isolated relay replayed 300 moving pictures from a Vodka recording at 25 Hz. It interrupted the transfer partway through one JPEG and delayed the retry. This exercise measures recovery against known timestamps. See the [live game comparison](camera-resume-live.md) for the previous build.

| Phone | Original frames | Original longest gap | Complete at interruption | Final copy frames | Copy longest gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fold7 cover | 143 | 520 ms | 120 | 241 | 40 ms |
| REDMAGIC 9 Pro | 93 | 440 ms | 88 | 177 | 40 ms |

We saw the countdown, unobstructed Stop button and reconnection notice on both phones. After six more pictures the REDMAGIC displayed 53% (94 of 177). The next Fold7 screenshot caught **Saving PC copy…**. All 418 copy timestamps matched the selected publications after subtracting the first timestamp. All four movies matched their handset hashes and decoded in full. We removed only these test movies and the separate preview app. The iFruit package paths and movie lists matched the starting inventories.

The physical preview used its own package and signing key. We compared all 31 code and resource entries with the pinned APK and verified the manifest changes for the preview package. The signed APK was tested separately on the emulator through loopback. Its SHA-256 was `3ca42cda5d092e50ffa536bbb46bb811143c706838808285792fa99b7e720a94`.

## Repeat the checks

Use the [Android test prerequisites](camera-pro.md#reproduction) with a disposable emulator. Run each command separately. To retain local screenshots set `IFRUIT_SCREENSHOTS` to a different private folder for each run.

```sh
bash android/tests/transport/run.sh
export IFRUIT_TEST_BUNDLED_APK=1
python3 android/tests/source_copy_emulator.py --limit
python3 android/tests/source_copy_emulator.py --long
python3 android/tests/source_copy_emulator.py --resume
python3 android/tests/source_copy_emulator.py --slow
python3 android/tests/source_copy_emulator.py --recover
IFRUIT_UPGRADE_FROM="$BUILD_55_APK" python3 android/tests/camera_emulator.py
```

The JVM tests interrupt the sample transfer at every byte, including the count, lengths and picture bodies. They check progress after each accepted picture, continuation failures and the two recording windows. The UI tests use delays only in a temporary relay build. Android’s UI inspector needs a stable interval to read a changing percentage. An initial continuous transfer completed before the inspector could read **Skip copy**. The test now pauses after known pictures, below the socket read timeout.
