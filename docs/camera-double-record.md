# Two Exit taps during a Camera Pro recording

**All eight recordings saved one playable clip and returned to portrait after one Back command.** The two Exit taps arrived 19–48 ms apart. Android committed the portrait 248–312 ms after the first touch. On all four Vodka takes the phone then stowed. On PengVIn it stayed open through the final status check.

The build 52 preview kept each phone’s [pacing preference](camera-pro.md#early-pacing-for-one-phone) when switching games. The relay confirmed the choice on every take. The 1,564 decoded frames had no presentation gap above 250 ms. Two short takes per combination cannot establish a reliable stall rate or isolate the effect of pacing. Earlier [single Exit recordings](camera-exit-recording.md) and [early pacing tests](camera-guard.md) did have long gaps.

## Results

Tap spacing, portrait commit and maximum video gap are in milliseconds. Video gaps use the saved file only. Early skips count pictures omitted by early pacing. Slow writes lasted at least 80 ms. Both counts cover the entire camera subscription, including time before and after recording.

| Game | Phone | Take | Pacing | Tap spacing | Portrait commit | Frames | Gaps over 250 ms | Max gap | Early skips | Slow writes |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | REDMAGIC | 1 | early | 43 | 300 | 150 | 0 | 189.88 | 109 | 3 |
| PengVIn | REDMAGIC | 2 | early | 43 | 248 | 167 | 0 | 105.17 | 157 | 0 |
| PengVIn | Fold7 | 1 | standard | 19 | 300 | 218 | 0 | 85.51 | 0 | 1 |
| PengVIn | Fold7 | 2 | standard | 19 | 309 | 217 | 0 | 90.47 | 0 | 4 |
| Vodka | REDMAGIC | 1 | early | 37 | 303 | 166 | 0 | 105.54 | 308 | 0 |
| Vodka | REDMAGIC | 2 | early | 48 | 290 | 153 | 0 | 95.21 | 316 | 0 |
| Vodka | Fold7 | 1 | standard | 19 | 312 | 260 | 0 | 130.8 | 0 | 1 |
| Vodka | Fold7 | 2 | standard | 24 | 311 | 233 | 0 | 109.28 | 0 | 5 |

No encoder queue overflow was reported. Each clip had 32–67 adjacent thumbnail pairs with a mean absolute grayscale change above three levels. The longest relay write lasted 249 ms. The desktop observer saw a 449 ms publication interval early in the first PengVIn camera session, outside the measured six-second pan. That interval spans pictures 22 and 23 of 446 in the session. The longest saved gap in that take was 190 ms. A movie alone cannot rule out an earlier stall in the viewfinder.

## What counts as a successful exit

We checked three separate results for each recording.

1. Android received both down/up pairs on the same viewfinder, while the game dispatched one Back. We read the game counter before recording and again 950 ms after the tap commands returned. The input trace proves two taps on the phone. It cannot establish that both requests reached the plugin.
2. The app handled the return to portrait, decoded and drew the matching picture and received a frame commit callback. A later hidden screen alone would fail the check. Commit time starts at the first Exit touch event and excludes physical display scanout.
3. The phone saved one new file. Its SHA-256 matched the private desktop copy. FFmpeg decoded the entire silent 512 × 512 H.264 track. We checked that timestamps increased, the clip duration matched the recording interval within one second and adjacent thumbnails showed changes.

## Test conditions

On December 29, 2026 we ran the local v1.0.0 packages from `4b4e6eb` on Linux with an RX 7900 XTX, 1920 × 1080 output and frame generation off. The packaged PengVIn plugin had SHA-256 prefix `d8e2329d388cde23`. The stock Vodka VISE plugin under Proton Experimental had prefix `7b62a42fd1883772`. We checked the staged binaries and runtime mappings. The host used private displays, separate profiles, the same copied save and a local observer writing frame metadata to RAM. The local model service was paused during each game.

We used a separate [instrumented build 52](../scripts/benchmark/build_control_probe.py) Android preview (`571abffe14b527f7`). Game and handset traffic crossed router Wi-Fi with no ADB forwarding. Debugging used USB on REDMAGIC and wireless ADB on Fold7. The latter can add traffic. For PengVIn the REDMAGIC went first. For Vodka the Fold7 went first. Each ran alone with the local observer. The optional PC copy and shared pacing were off.

The game loaded with the character in a stopped truck. On each runner an initial attempt from the phone grid left the viewfinder closed. We put the game phone away, got out, confirmed the character was on foot and opened Camera again. No recording started during the vehicle attempts. A missing vehicle reading during startup did not prove the character was on foot.

We selected Early on REDMAGIC and Standard on Fold7 during secure pairing with PengVIn. We kept the app preferences for the second pairing on Vodka. Both PC defaults were standard. Before each take we checked the effective mode beside Gyro, closed the dialog and verified the viewfinder route. After tapping Record on Android we checked the red recording indicator before and after the pan. We replayed six seconds of that phone’s previously filtered movement through the desktop look API. Both games rendered fresh footage. This bypasses live sensor input and its network path. Tap injection, screen capture and app inspection add time and network load.

We matched all 4,836 nonzero desktop camera publication timestamps to relay decisions. Two additional pictures had a zero timestamp and were excluded from this match. No decisions were evicted. We removed the eight verified preview exports and both temporary Android apps, compared the original companion package paths and movie lists, and verified all 108 original save hashes. The local model service passed its health check after restoration.

See the [relative timing and clip measurements](camera-double-record.json) and [repeat procedure](../scripts/benchmark/README.md#two-exit-taps-while-recording). The raw videos and movement traces stay private. The [signed build 52 recording check](camera-guard.md#signed-upgrade-and-recording) used a disposable emulator with prerecorded footage. This live study used the preview, so it leaves the signed build on physical hardware, longer sessions, native Windows and other runners unverified.
