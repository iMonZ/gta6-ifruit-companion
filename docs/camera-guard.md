# Early pacing for Camera Pro

**Keep the default on a good connection.** If you see long pauses during a fast camera turn, [try early pacing](camera-pro.md#early-pacing-for-one-phone). On a controlled Vodka replay it helped REDMAGIC substantially. Fold7 saved fewer long gaps but had slightly older pictures on average and fewer visible changes. These are short local tests on one network.

## How it works

The native relay normally waits for an 80 ms socket write before it slows that viewer for three seconds. With `IFRUIT_CAMERA_GUARD=1`, even before the first slow write, each timed HTTPS subscription spends a separate 500,000 byte/s allowance. A 25,000-byte picture uses 50 ms of that allowance. The relay keeps up to 32 ms of credit for uneven arrivals and caps the cost of one picture at 100 ms. Actual bandwidth can exceed the target. It includes the framed JPEG and excludes TLS, TCP and retransmissions.

New routes always get their first picture. The relay can skip a later picture without sleeping or delaying the game's reader. JPEG detail stays unchanged. The optional PC copy sees the incoming pictures before pacing. After a slow write, the usual reactive policy takes over, including any enabled sharing. Turning off ordinary pacing disables early pacing too. Desktop HTTP, browser streams without the timing header, controls and Android tile video are outside this change.

## One viewer over router Wi-Fi

These four rows summarize eight recordings with the same 300 timed JPEGs from a moving stock Vodka camera repeated at 44 Hz. Each phone ran alone alongside a local desktop observer. Each condition has two 22-second windows per phone. The app recorded the received game viewfinder as a silent H.264 movie.

| Phone | Early pacing | Mean p95 age | Time over 250 ms old | Video gaps over 250 ms | Worst gap | Changed pairs | TCP Mbit/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| REDMAGIC | Off | 480 ms | 20.34% | 6 | 727 ms | 259 | 3.76 |
| REDMAGIC | On | 69 ms | 0% | 0 | 68 ms | 296 | 4.03 |
| Fold7 | Off | 365 ms | 10.75% | 6 | 636 ms | 301 | 3.92 |
| Fold7 | On | 367 ms | 11.46% | 3 | 523 ms | 272 | 3.79 |

The two REDMAGIC baseline sessions had 14 and 16 socket writes lasting at least 80 ms. Neither early-paced session had one. On Fold7 the counts were 14 and 15 at baseline versus 15 and 10 with pacing. One early-paced Fold7 write took 1.42 seconds. Across all eight windows, desktop observer gaps stayed under 25 ms.

We used the same Linux test relay binary (SHA-256 prefix `0c247dfd8bb85163`) with early pacing off, on, on, off for REDMAGIC and reversed the order on Fold7. The relay logged its setting per subscription. The instrumented Android build 51 used the normal Wi-Fi mode. The desktop and handset used router Wi-Fi without ADB tunnels. REDMAGIC used USB debugging and Fold7 used wireless debugging. Phones ran sequentially, so network conditions could change.

Age measures scheduled desktop publication to the latest Android decoder handoff every 10 ms, including time spent waiting for the next picture. It excludes physical scanout. We averaged the two p95 values and old-picture percentages separately. The fastest uptime probes took 19–33 ms and offset estimates differed by up to 7.55 ms. The small Fold7 difference is inconclusive. The TCP column uses changes in bytes sent over sampled window duration. It can rise if pacing prevents prolonged stalls.

All 3,518 frames decoded. Changed pairs count adjacent 32 × 32 grayscale thumbnails differing by over three levels on average. The short clips start at different phases of the same loop, so counts can differ with framing and timing. See [measurements](camera-guard.csv), [relative traces](camera-guard.json.gz) and the [repeat procedure](../scripts/benchmark/README.md#early-camera-pacing).

## Packaged plugins in both games

On December 29, 2026 we enabled early pacing in the locally packaged v1.0.0 plugins and repeated the [single Exit recording test](camera-exit-recording.md). All eight recordings saved and decoded, with **1,642 frames** in total. Each Exit dispatched one Back and committed a portrait on Android. Both live games used the same signed APK in their bundles as the previous builds. The handsets used the separate build 51 control preview for timing.

Each cell lists the two takes in order. Skipped counts cover early pacing only. Writes count socket writes lasting at least 80 ms over each subscription, including time outside the recording. Exit measures Android touch event to portrait frame commit. The media gap columns use only the saved clip.

| Game | Phone | Pictures skipped early | Slow writes | Exit in ms | Frames | Gaps over 250 ms | Longest gap in ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vodka | REDMAGIC | 277 / 316 | 0 / 0 | 257 / 245 | 170 / 168 | 0 / 0 | 79 / 86 |
| Vodka | Fold7 | 98 / 123 | 11 / 13 | 304 / 285 | 204 / 186 | 2 / 1 | 546 / 296 |
| PengVIn | Fold7 | 1 / 0 | 0 / 3 | 266 / 346 | 270 / 215 | 0 / 1 | 82 / 394 |
| PengVIn | REDMAGIC | 3 / 5 | 0 / 0 | 277 / 276 | 215 / 214 | 0 / 0 | 81 / 90 |

The [earlier Vodka REDMAGIC trials](camera-exit-recording.md#what-happened-after-exit) had 10 gaps above 250 ms and committed the portrait in 574 and 596 ms. This time neither recording had a long gap. The two Fold7 recordings on Vodka still had three long gaps between them and the worst grew from 295 to 546 ms. PengVIn sent smaller pictures at a lower rate and seldom reached the early pacing threshold. Its second Fold7 take triggered reactive pacing even though early pacing had skipped nothing. Network conditions, traffic in the scene, phone order and clip lengths differed between sessions. The live runs establish that the packaged option worked. Two takes per combination cannot establish a general speedup.

We matched every nonzero publication timestamp seen by the desktop during the eight camera routes to exactly one relay report, 3,866 timestamps in total. No decisions were evicted. Both timed streams on each phone stayed on router Wi-Fi with no ADB forwarding. The PC replayed six seconds of the handset's previously recorded movement through the game look API. Neither live sensors nor physical display scanout was measured. The extra PC recording was off. Wireless debugging on Fold7 can add traffic.

We used isolated Linux sessions at 1920 × 1080 on an RX 7900 XTX with copied saves. Stock Vodka ran under Proton Experimental with VISE 0.9.8. PengVIn reported 0.3.3. The staged plugin SHA-256 prefixes were `ead1905ba94138a5` for Vodka and `ee3c18517632aaa2` for PengVIn. We checked the loaded module path and matched PengVIn's managed relay to its packaged executable. We rebuilt all nine package artifacts with matching checksums and the same signed Android APK. We removed the isolated previews and their verified test movies. The original application paths, movie inventories and 108 save hashes matched after cleanup.

Use the [recording verifier](../scripts/benchmark/README.md#exit-during-a-recording) with [these live traces](camera-guard-live.json). The extra subscription object includes the enabled settings, counters and decision totals. The matched field counts nonzero desktop publication timestamps found in that subscription. The videos, connection details and original motion traces remain private.

## Per-phone selection in build 52

In **Setup → Camera pacing**, [choose the mode](camera-pro.md#early-pacing-for-one-phone) for this phone. Follow PC sends no override. On a secure timed camera stream the Android app can request early or standard pacing. The native relay applies the setting to that subscription and confirms the effective mode. The gear beside Gyro shows the response. An older PC can still stream without confirming a mode.

On December 29, 2026 we paired two separate build 52 preview installations to the packaged Linux relay over router Wi-Fi. Both viewed the same 300-picture Vodka loop at 44 Hz simultaneously. We selected Standard on Fold7 and Early on REDMAGIC, then closed and reopened the apps between PC configurations. We checked both gear dialogs and closed the streams one at a time to match them to completed relay reports.

| PC configuration | Fold7 confirmation | REDMAGIC confirmation | Pictures skipped early, Fold7 / REDMAGIC |
| --- | --- | --- | ---: |
| Standard default | Standard | Early | 0 / 934 |
| Early default | Standard | Early | 0 / 67 |
| Pacing disabled | Off | Off | 0 / 0 |
| Previous relay from `15ace77` | Unavailable | Unavailable | Unmeasured |

The first two rows had reactive pacing enabled for both phones and early pacing enabled only for REDMAGIC. Disabling pacing on the PC disabled both mechanisms for both viewers. Session lengths and socket stalls varied. These counts verify the selected policy, not its performance. The old relay lacks per-phone confirmation. Its unavailable message does not mean that it ran without pacing.

SHA-256 prefixes were `545153084a31746e` for the new relay, `fd4f7e907e8cc451` for the previous relay and `fc2dd96af9c9c7e4` for the separate Android preview. Debugging used USB on REDMAGIC and wireless ADB on Fold7. No ADB tunnels were active. Both previews were removed and the original package paths and movie lists matched the preflight snapshots. This exercise used prerecorded game pictures. We did not record on either physical phone or launch a new game for this check.

### Signed upgrade and recording

A disposable Android 16 x86-64 emulator upgraded from the [signed build 51](camera-signed.md) to the bundled build 52 APK (`8d1df91181651d6246c3de967cab7a4a940a7c4d76dfab8352a97073fe7cd09f`). The old test connection reopened and the haptics preference survived. Camera pacing started on Follow PC. After secure pairing with Early selected, the gear confirmed early pacing both before and after a forced app restart.

The first run ended before the recovered draft playback check. A fresh run against the same replay completed all three playback and clip detail checks. The volume-down shortcut stopped the first recording. We interrupted a second recording, saved the recovered draft and checked that both previous files retained their SHA-256 digests.

| File | Decoded frames | Seconds | First picture correlation during replay |
| --- | ---: | ---: | ---: |
| Phone recording | 123 | 5.81 | 0.9979 |
| PC copy | 127 | 5.77 | 0.9983 |
| Recovered draft | 116 | 5.54 | 0.9970 |

The emulator printed decoder warnings during playback. We compared the player's returned first picture with an independent FFmpeg decode. This check does not verify every displayed frame. The [test procedure](../scripts/benchmark/README.md#early-camera-pacing) uses a disposable emulator. Two local packages from the same final sources and pinned APK matched across all nine artifact checksums.
