# Camera Pro pan response on Vodka

The updated desktop plugin makes slow turns register and reins in fast turns. In two passes at eight horizontal speeds, Vodka’s median picture speed stayed within 9% of the previous PengVIn measurement at every speed. A replay of hand movement showed a tradeoff. The Fold7 picture moved farther during a hold. The REDMAGIC picture moved less.

Start with the default sensitivity if you had raised it to make small turns register. For a locked shot, tap **Gyro** to pause motion input. The Android app stays on build 51. The change is in the desktop plugin, so it applies to relative camera commands even when the Android filter is off.

The [subsequent phone replay](camera-wifi.md) found different pan speeds over Wi-Fi. The local results below describe only the desktop input path.

## Horizontal pans

Picture speeds are in pixels per second in the 512 × 512 game viewfinder. Each cell is the median of four one-second pans, two in either direction at 50 commands/s. The two reference columns come from the [previous experiment](camera-motion-51.md). Both new passes used the same game session. During part of the first pass the desktop also downloaded build tools. The second ran after that work stopped.

| Input counts/s | PengVIn reference | Previous Vodka | Updated Vodka | Updated repeat |
| ---: | ---: | ---: | ---: | ---: |
| 25 | 7.02 | −0.04 | 7.00 | 7.04 |
| 50 | 9.87 | 0.08 | 9.11 | 9.30 |
| 75 | 11.43 | −0.10 | 10.84 | 11.07 |
| 100 | 13.45 | 0.50 | 12.76 | 13.17 |
| 125 | 16.95 | 4.96 | 15.48 | 15.64 |
| 150 | 18.63 | 15.86 | 18.51 | 18.17 |
| 200 | 24.99 | 72.43 | 23.79 | 24.15 |
| 300 | 40.27 | 387.27 | 40.28 | 41.27 |

The previous plugin scaled the last command by the interval since the one before it. Small movements often stayed below the game's stick dead zone. Larger movements hit a steep acceleration curve. The [new controller](../pengvin/ifruit-companion/src/camera_motion.rs) estimates speed with a 35 ms time constant and groups arrivals less than 6 ms from the start of a burst. It compares net travel with total travel over a longer, 160 ms time scale. Consistent turns receive more help crossing the dead zone. A strong reversal resets direction history. The output vector is bounded to one stick radius and expires after 45 ms. Sending a zero vector clears it immediately.

## Handheld input replay

Numbers are mean picture travel in pixels across two holds totaling 3.95 s, four rounds per cell. Each column used the same two recordings. Build numbers identify the Android filter. The previous plugin measurements come from the build 51 study.

| Recorded input | Previous with 49 | Updated with 49 | Previous with 51 | Updated with 51 |
| --- | ---: | ---: | ---: | ---: |
| Fold7 | 0.91 | 1.07 | 0.74 | 1.82 |
| REDMAGIC 9 Pro | 4.44 | 2.42 | 4.36 | 3.43 |

The second Fold7 hold accounts for 1.29 px of the updated 1.82 px. Its early commands move in a consistent direction. Disabling compensation for every short, consistent movement would also suppress small intentional turns. No-input controls in this session averaged 0.235 px/s, about 0.93 px over the two holds. Shifting the scoring offset from 50 ms to 0 or 100 ms gave 1.82 px on Fold7 and 3.43–3.44 px on REDMAGIC.

With the new plugin, build 49 produced less travel on both recordings than build 51. The [PengVIn comparison](camera-motion-51.md) favored build 51. A global filter change needs more evidence, including different people and real handheld recordings. These two traces cannot establish how steady a particular user will be.

We rejected the first desktop candidate (`v1`). It used a shorter 100 ms direction history and a more permissive threshold. With build 51 it measured 2.84 px on Fold7 and 12.54 px on REDMAGIC, and its fastest test pan measured only 32.57 px/s. The packaged controller is `v2`.

## Uneven updates, reversals and stops

The following one-second pans sent the same total travel at different rates, once in each direction. The last column sent pairs of half-steps back to back every 40 ms. Values are median horizontal picture speeds in px/s.

| Counts/s | 25 Hz | 50 Hz | 100 Hz | Paired |
| ---: | ---: | ---: | ---: | ---: |
| 50 | 9.49 | 9.11 | 9.30 | 9.00 |
| 150 | 18.68 | 18.43 | 18.18 | 18.36 |
| 300 | 42.46 | 41.72 | 40.87 | 41.50 |

- Adding an 8 Hz perpendicular sine wave with a peak of 15% of the horizontal speed changed the median horizontal response by less than 2.1% at 25, 75 and 150 counts/s. At 30% it slowed those pans from 7.29 to 2.67, 11.28 to 5.28 and 18.87 to 14.56 px/s. Shaky slow turns can still feel sluggish.
- Across 12 reversals, the first local game picture moving in the new direction arrived a median **127 ms** after the scheduled reversal (113–145 ms). The last step larger than 0.2 horizontal pixels arrived a median **109 ms** after the scheduled end of movement (95–117 ms). During the final 250 ms of each stop the total tracked travel stayed below 0.10 px. These times include input processing, game rendering, capture and local delivery. They exclude the handset, Wi-Fi and screen presentation.
- Two diagonal trials moved the picture in opposite directions on both axes. Equal stick components produced unequal horizontal and vertical picture travel. Only the horizontal response has been calibrated here.

## Reproduce the measurement

Use the [replay procedure](../scripts/benchmark/README.md#measure-game-picture-movement-during-gyro-replay) and [per-window results](camera-response.csv). We ran the stock Vodka executable from the [build 51 study](camera-motion-51.md) under Proton with VISE 0.9.8, frame generation off, the reference queue settings, an isolated profile and a copy of the same starting save. The player exited the truck and aimed at its side. The scene and frame rate can differ across launches. The input client and the observer used loopback. The private source recordings came from physical handsets. The test did not stream live from them.

- Select `candidate=v2` and `delay_ms=50`. Compute median horizontal speed as `−direction × 1000 × dx_px / elapsed_ms` across rows in each group. For `curve` and `repeat`, pan labels give counts/s, direction and repetition. In `burst`, rate labels give counts/s, Hz (0 for pairs) and direction. In `extra`, wobble labels give counts/s, perpendicular percentage and direction. Wobble trials lasted 1.4 s at 50 Hz. Diagonals used ±4.24 on both axes per step at 50 Hz.
- For `holds`, sum `path_px` over all eight windows per phone and Android build and divide by four. Labels give phone, interval, build and round. The two additional offsets reuse the same pictures. Exclude the control pans and stills.
- For `reverse`, send ±6 counts every 20 ms for 700 ms and reverse for 700 ms. For `flip`, use the labeled speed and direction for 800 ms each way. Leave 450 ms after the last input interval. For these columns use the original arrival times without a scoring offset. Track consecutive pictures starting 150 ms before the reversal. Use the arrival time of the second picture for each step. Record the first opposite horizontal step over 0.2 px relative to the reversal (`reverse_ms`), the last absolute horizontal step over 0.2 px relative to the scheduled stop (`last_motion_ms`) and total two-axis path from 200 ms after stop to the end (`rest_px`).

Across both candidates, 277 primary windows contained 17,136 pictures. Of these, 169 windows and 10,335 pictures used the packaged controller. The longest inter-picture gap was 91.19 ms. Every displacement had at least 228 consistent tracks. The largest dispatch delay was 6.49 ms across both candidates and 4.68 ms for the packaged controller. All windows passed the route, timing and image checks. The 78 extra rows at 0 and 100 ms add no independent trials.

The tested ASI has SHA-256 `44bba6b5c9cc29a3db21a8ef240439020bb8650bd4e611159041f023c4013247`. It matched the plugin in the final local VISE archive. The standalone source passed a Windows MSVC cross-check against Vodka revision `1066fa2b18151d5fef750e64839d47a477320fbc` with warnings. Only the VISE plugin ran in game for this experiment. Other runners, vertical response, zoom levels, live Wi-Fi latency and physical screen presentation remain unverified for this change.
