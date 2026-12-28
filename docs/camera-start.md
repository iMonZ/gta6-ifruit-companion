# Camera Pro recording start · build 37

This report covers build 37. [Build 38](camera-stop.md) addresses missing pictures near Stop.

A JPEG can arrive after Record even when the game published it before Record. Build 36 used the first timed arrival to place every subsequent picture. A backlog across the tap could make a recording run long.

## What the earlier movies show

We matched pictures from the [build 36 live recordings](camera-transfers.md) using the [local comparison tool](../scripts/benchmark/README.md#camera-pro-recording-start). On REDMAGIC, 651 matching pictures in Vodka trial 4 appeared a median 1,205.52 ms later in the original than in the PC copy. The 10th and 90th percentiles were 1,205.51 and 1,205.54 ms. The other run had 589 matches with all three percentiles at 1,223.81 ms. The alignment stayed nearly constant. These files cannot distinguish the delay in starting the PC capture from the error in placing the first arrival.

## How build 37 sets the clock

The reader keeps the largest publication time minus local arrival time in each of four recent one-second buckets. This chooses the smallest observed delivery delay without synchronizing the two devices. Only numbers survive between frames. A new connection, changed camera route, untimed picture or backwards source clock invalidates the estimate.

At Record the queue uses that history to project the tap into the game clock. The displayed still remains at zero. The queue skips earlier publications for both the original and the requested PC range. It keeps the spacing of delayed arrivals. If delivery improves enough to place a picture more than one sample period ahead of its arrival, the recorder corrects that lead. Large clock jumps retain the existing discontinuity handling. Without recent history the first timed arrival still anchors the clip. The live decoder is unchanged.

The estimate includes the best observed transit time. If the entire preview was delayed, it cannot establish an exact capture boundary. The relay starts its independent buffer only after receiving the request. Its copy begins at the first eligible picture, ends no later than the last observed publication and can still be shorter. Neither path invents frames to span a gap.

## Controlled Wi-Fi replay

Each build recorded two delayed starts on each handset. A desktop fixture looped 500 game JPEGs from Vodka with a publication interval of 33,333 µs. It held one picture for 840 ms starting about 390 ms before the test issued Record and skipped 25 intervening publications. This created a known late first picture upstream of the relay. It does not establish the cause or frequency of real network delays. Each build also recorded a 50-picture PengVIn loop without the induced pause. Both handsets ran together, build 36 first, through the same build 36 relay. The device scripts timed the input commands with /proc/uptime. The bracket includes command overhead.

| Delayed start | Fold7 original minus command bracket | REDMAGIC original minus command bracket |
| --- | ---: | ---: |
| 36, first | +624 ms | +535 ms |
| 36, second | +914 ms | +842 ms |
| 37, first | +5 ms | −52 ms |
| 37, second | −56 ms | −675 ms |

Build 37 rejected one stale first picture in all four delayed starts. Its projected time was 456–528 ms before Record. The second REDMAGIC repeat exposed a different limit. The last encoded picture preceded Stop by 626 ms. The two copies in that repeat lasted 17.10 and 16.63 seconds. In the runs without injection all four originals were within 113 ms of the command bracket. The short PengVIn loop repeated too often to estimate picture offsets reliably.

## Live game runs

Both handsets recorded at once through the packaged Linux relay on the same Wi-Fi router as the PC. We checked the Wi-Fi routes and active relay peers and verified empty ADB forwarding and reverse lists. REDMAGIC used USB ADB. Fold7 used wireless ADB. The phones ran build 37 previews with a separate application ID and the same Android source as the package. The local model service was stopped for the game runs. Both game profiles had separate save copies, frame generation off and JPEG quality 62. We checked the plugins and relay against the distribution.

Each completed sweep used 54 seconds of horizontal camera movement, reversing direction every 56 commands. The first full sweep used the on-screen button. The second used injected Volume Down events. These tests cover game-to-phone viewfinder recording. Physical button feel, the handset camera, the Android mirroring tile and GPU presentation delay require separate tests.

The first PengVIn attempt left camera mode after 34 seconds and a look request returned an error. No manual Stop was issued. Each phone saved a 655-frame original. This interruption is trial pg1. We moved away from the shop and reopened the camera for pg3 and pg2 in that order. The first Vodka launch stopped progressing before the game window appeared, with no plugin endpoint available. A fresh launch of the same disposable profile succeeded. We exited the truck to record on foot.

| Game and input | Phone | Pictures before Record skipped | Last picture to Stop (ms) | Median original minus copy (ms) | Gaps over 250 ms, original / copy |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn button | Fold7 | 0 | 4 | 43 | 16 / 0 |
| PengVIn button | REDMAGIC | 0 | 1,043 | 51 | 19 / 0 |
| PengVIn volume | Fold7 | 0 | 64 | 34 | 19 / 0 |
| PengVIn volume | REDMAGIC | 4 | 66 | 418 | 26 / 0 |
| Vodka button | Fold7 | 2 | 229 | 128 | 18 / 0 |
| Vodka button | REDMAGIC | 0 | 234 | 120 | 21 / 0 |
| Vodka volume | Fold7 | 2 | 15 | 127 | 8 / 0 |
| Vodka volume | REDMAGIC | 3 | 35 | 54 | 16 / 0 |

The recorder excluded 11 early pictures across four full runs. No original overflowed its queue in gameplay. The eight optional copies appeared 5.18–11.71 seconds after the slower Stop command returned, measured by polling. Their longest internal gap was 114.06 ms. A smooth copy can still miss the end. In pg3 on REDMAGIC the recorder ran for 54.319 seconds but its last picture was at 53.276 seconds. Both files ended early because the copy ends at the phone's last received publication. The measurements do not isolate the source of this stall.

The two REDMAGIC Vodka pairs had much smaller offsets than the earlier runs. The scene, delivery delays, PC request times and command scheduling varied. Only the controlled replay tests the same induced delay on both builds. No conclusion about faster Wi-Fi follows from these numbers.

## Checking the evidence

The [per-recording CSV](camera-start.csv) contains 12 replay and 10 gameplay rows. Each row covers one phone and both files where available. The replay trial numbers 1–3 use build 36 and 4–6 use build 37. In gameplay, pg1 was interrupted, pg3 and vod1 used the button, and pg2 and vod2 used the volume shortcut. Empty fields indicate unavailable measurements.

- `wallUs` is elapsed time from attaching to detaching the queue. `spanUs` is the interval from first to last encoded presentation time, excluding the MP4's final hold. Their difference is the signed gap to Stop. This measures the movie timeline, not the time the encoder finished.
- `firstReadUs` and `firstMappedUs` place the first arrival and its estimated publication relative to Record. `beforeStart` counts excluded pictures. `correctedUs` sums subsequent lead corrections. `overflow` counts dropped queue entries.
- `motion` counts adjacent thumbnail changes above three grayscale levels on average. Offsets come from matched pictures. Gaps count adjacent presentation timestamps, so they exclude missing time beyond the last sample.
- All 24 replay movies and 18 game movies matched their handset SHA-256 digests and decoded to 27,743 frames total. Each had one silent 512 × 512 H.264 track starting at zero with a keyframe and strictly increasing timestamps. The separate signed APK test on an Android emulator produced 404 original frames and 403 PC frames over 32 seconds, plus 22 frames after interruption. It used a loopback fixture with ADB reverse confined to the emulator.

Run `bash scripts/check.sh` for the queue tests, `IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py --long` for the packaged test and the [clock and picture checks](../scripts/benchmark/README.md#camera-pro-recording-start) for local traces and files.
