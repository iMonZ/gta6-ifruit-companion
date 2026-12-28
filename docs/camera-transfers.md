# Camera Pro transfers during live gameplay

[Setup](camera-pro.md#save-a-second-video-from-the-pc) · [Measurements](camera-transfers.csv) · [Build 35 replay](camera-budget.md)

**All eight requested PC copies saved in the completed build 36 sweeps.** The originals had 160 frame intervals longer than 250 ms. The corresponding copies had none. Copying can take several seconds and can shorten the clip. Check both files before deleting either.

## Why a saved original could have no second movie

Both phones saved their originals in two 54-second PengVIn sweeps on build 35. Only one of the four optional copies appeared. A further run used the same code with extra logging. The Fold7 opened a transfer of 932 pictures. About 4.5 seconds later, Android canceled it from `MainActivity.present`. The game still reported the same camera route. The REDMAGIC finished its 924-picture transfer. The first two sweeps lacked this diagnostic, so we cannot attribute each missing movie to that cause.

The app evaluated whether a player could start recording every time a new live picture arrived, including after Stop. A temporary loss of controls could therefore discard an in-progress download. In a separate test, the signed build 35 APK lost a delayed transfer when the fixture briefly reported a view-only camera on the same route. The first attempted change still failed because Android cleared the camera flag while disabling controls.

Build 36 retains the camera identity reported by the game separately from permission to operate the camera. It checks the session, camera state and route during transfer. A different route in the frame stream also stops the copy, even if the status update has yet to arrive. The capture and gesture checks stay in place. The downloaded sequence remains bounded by the timestamps fixed at Stop and the original route. Backgrounding the app ends the session. **Skip copy** cancels the download. Errors now log the stage and exception class without logging network addresses or file names.

## Method

- The two physical phones used the same router as the Wi-Fi desktop. We checked handset Wi-Fi routes, the desktop interface, Android relay peers and empty ADB forward and reverse lists. The Fold7 used wireless debugging and the REDMAGIC 9 Pro used USB. The test app was a separate debug-signed preview with matching Android sources and resources. Emulator checks used the bundled signed APK separately.
- Each sweep alternated horizontal look commands at JPEG quality 62, changing direction every 56 commands. The target was 54 seconds. Timing includes the slower Stop command. The phones captured concurrently. The game status was sampled about twice per second. The volume shortcut used injected Android Volume Down events, so mechanical switch behavior remains untested.
- The desktop ran isolated copies with frame generation off, a separate save and the packaged Linux relay. The local model service was stopped during game measurements. PengVIn reported 0.3.3 at `921253f5` with local changes. Both PengVIn launches started from the same copied save.

## Reproducing the transfer checks

- Run `bash scripts/check.sh`. The camera policy cases include both scoped and unscoped input, missing status, an expired preview, a view-only camera, stowing, hidden phone and invalid or changed routes.
- Run `IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py --slow` with the Android test environment. The disposable emulator uses loopback and ADB reverse. The test relay delays each picture by 180 ms. Only the test helper has this delay.
- Build 36 saved a 54-frame original and 53-frame copy across the control interruption. **Skip copy** left the 38-frame original unchanged. Changing to a different camera route during transfer left the 50-frame original unchanged. Leaving the camera while still recording saved a 21-frame original. All five files decoded and contained 12 moving marker positions each.

## Live recording runs

PengVIn trials 1 and 2 used build 35. Trial 3 added diagnostic logging. Trial 4 on build 36 lost the camera route after about 49 seconds. A look request returned an HTTP error and the game showed an NPC confrontation shortly afterward. The exact reason the route changed is unknown. Neither phone received a manual Stop. Each saved a 928-frame original lasting 49.33 seconds. This interruption is included in the CSV and excluded from the manual-stop comparisons.

After moving away and reopening the camera, we ran trial 6 with the on-screen button and trial 5 with Volume Down, in that order. The scene changed, so measuring a causal change in frame rate between versions would require another control.

Vodka ran under Proton Experimental with VISE 0.9.8 and the packaged plugin. We left the truck and opened the camera on foot. In trial 1 the desktop process issuing look commands terminated before the planned Stop. The game and both Android recordings remained active. The test stopped both phones using the recording button around 45 seconds after starting, and both copies appeared. This shortened trial has no final command count or frame-counter delta. It is excluded from the full-length comparison.

The measurements cover game viewfinder recordings delivered to Android. They do not measure handset camera capture, Android-to-game mirroring, GPU queue latency or touch response. The file columns describe one saved track each. Command counts and game-frame deltas refer to the shared sweep. Count these only once per game and trial. A gap is the interval between adjacent presentation timestamps. The CSV omits appearance times for interrupted or intentionally canceled copies. Other times measure the first file listing after the slower Stop returned, with roughly one-second polling.

## Build 36 paired results

The table compares the original with its copy from the same Stop. Each row is one phone in one sweep. The two PengVIn sweeps accepted 1,604 look requests each and the two Vodka sweeps accepted 1,584 each. The on-screen button came first in each game. The Volume Down events left both media volume indices unchanged.

| Game | Control | Phone | Gaps over 250 ms | Longest gap (ms) | Frames/s | Copy appeared (s) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Record | Fold7 | 12 → 0 | 641 → 109 | 14.19 → 14.45 | 5.89 |
| PengVIn | Record | REDMAGIC | 15 → 0 | 509 → 109 | 14.04 → 14.31 | 8.51 |
| PengVIn | Volume Down | Fold7 | 9 → 0 | 590 → 101 | 16.45 → 18.58 | 8.45 |
| PengVIn | Volume Down | REDMAGIC | 13 → 0 | 554 → 101 | 15.96 → 18.3 | 10.61 |
| Vodka | Record | Fold7 | 22 → 0 | 887 → 69 | 17.16 → 25.47 | 11.73 |
| Vodka | Record | REDMAGIC | 27 → 0 | 682 → 69 | 17.26 → 25.46 | 12.77 |
| Vodka | Volume Down | Fold7 | 27 → 0 | 892 → 71 | 16.82 → 25.65 | 6.9 |
| Vodka | Volume Down | REDMAGIC | 35 → 0 | 663 → 71 | 15.67 → 25.66 | 12.74 |

The four PengVIn originals had 3,241 changed thumbnail pairs and the copies had 3,507. The four Vodka originals had 2,532 and the copies had 3,537. On REDMAGIC, the two Vodka copies were 1.23 and 1.26 seconds shorter than the originals. The [build 37 timing investigation](camera-start.md) matched pictures in these pairs. The copy uses game publication times and can miss the edges of a recording. It cannot fill a gap in the game itself. An earlier build 35 copy retained a 485 ms gap.

In Vodka trial 3 both phones used **Skip copy** after a 42-second recording. The controls were tapped about 2.8 seconds after Stop on REDMAGIC and 5.6 seconds on Fold7. Each phone retained just its original, with a matching SHA-256 and no private draft left over.

All 32 transferred movies, including partial runs and diagnostic tests, matched handset SHA-256 values and fully decoded. The files contained 30,796 frames over 1,668.52 seconds. Each had one silent 512 × 512 H.264 track with an opening keyframe, strictly increasing presentation timestamps starting at zero and at least 413 changed thumbnail pairs. Recheck local footage with `python3 scripts/benchmark/clips.py --motion FILE.mp4`. A pair counts when the mean absolute change between adjacent 32 × 32 grayscale thumbnails exceeds three levels. The two handsets shared the network, and the number of sessions is too small to estimate a general failure rate.
