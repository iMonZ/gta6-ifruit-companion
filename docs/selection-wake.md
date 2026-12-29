# First input after wake on VISE

## Which screen opened?

We reproduced a fast wake with **no Camera tap**. On the 18th wake in a fresh Bogdy session using the [fixed 900 ms guard](bogdy-wake.md), the first waiting status arrived 70 ms after unlock. We saved the latest game JPEG at 997 ms and stopped before sending a touch. The game was already displaying a conversation. It remained there two seconds later. The preceding 17 attempts had opened and exited Camera. This establishes that a conversation can precede a tap. It cannot identify the starting screen of earlier attempts for which only the end state was captured.

We now [compare the central icon rows](../scripts/benchmark/README.md#first-tap-after-waking-on-foot) with a known home screen before sending a benchmark tap. The probe compares a 404 × 230 region starting at (50, 440) on a 512 × 1024 portrait. It measures mean absolute channel difference on an RGB scale from 0 to 1. A difference of 0.075 or more, or a check taking over 100 ms, stops the probe. A mismatch stays in the record as a skipped attempt. The held-out conversation measured 0.476 against the reference. The icon comparison runs in the lab only. The shipped plugin does not inspect the text of messages, require a reference screenshot or call ImageMagick.

**A matching grid does not prove that Select will reach the right item.** In [the first candidate](wake-selection-pilot.csv), the 17th tap reached Reminders even though the central icons matched exactly. The next wake displayed a conversation. The comparator rejected that frame and sent no touch. Of 32 wakes, 30 completed both actions, one tap failed and one was withheld. We kept both outcomes. The candidate checked repeated selection identity but could count a selection remembered by a background list.

## How controls become ready

The final plugin only counts an item when the game's UI thread sees it selected in an active list accepting input. Each sample represents a real paint. A retained layer with no selected item cannot qualify. The game tick reads a copy without waiting on the paint lock. It never follows the widget pointers.

- The same widget, containing list, layer, root and rounded position must persist for at least 120 ms of paint time. A missing sample, loss of focus or a gap over 80 ms breaks the sequence.
- With that evidence, controls can become available after 450 ms from first visible portrait. Otherwise the original 900 ms path remains available. Both require two consecutive eligible ticks.
- The preview remains live during the wait. Existing touch rejection, stow and route-change handling remain in effect. A returned portrait from Camera does not restart the wait unless the game hid the phone first.

## Setup and controls

The game runs used the copied profiles, saved game and warm caches from the [fixed-wait study](bogdy-wake.md), with the character on foot and the desktop recorder in RAM. We ran the same 12 scheduled delays and then a batch with no intentional delay, opening a new local connection for each wake. Each row in the CSV files represents one unlock request. The first picture, waiting status, ready status and tap are relative to that request in microseconds. The comparison time is separate. Response times start after the comparison and end at a complete JPEG. A second local viewer independently observed matching routes. The two desktop receipts do not measure Android display time.

The diagnostic plugin was `c7473e3dcf101a74`, the pilot `ba135da815d37122` and the final VISE plugin `0555e27c99a468ce` (SHA-256 prefixes). The first final-build Bogdy launch stayed black for over a minute. The VISE log stopped after map sprite setup, before the entry for loading iFruit. No game API listener appeared. We stopped that private launch, restored the copied installation and repeated with another fresh copy. The same plugin then loaded. Stock Vodka also stalled on an isolated launch at the same VISE log line. After 70 seconds the companion ASI was absent from the process's mapped files. We closed the private run and verified the plugin, configuration and saves during rollback. The last log entry locates a point in startup. It does not identify the cause of the stall. The [follow-up startup checks](vise-startup.md) include a read-only diagnostic and 16 launches with and without the plugin.

### Bogdy desktop results

The [final Bogdy run](wake-selection-bogdy.csv) produced 31 successful open/exit pairs from 32 wakes. Trial 10 opened a message thread. The waiting status arrived after 56 ms. The icon comparison measured 0.476 and the probe stopped before sending a tap. We stowed manually and started the next independent trial. The desktop recording showed the grid for the other 31 wakes. The pilot's Reminders failure did not recur in this run. That does not establish that it is fixed.

Here are the medians from the last 20 immediate trials on each build, in milliseconds. Both groups completed 20 opens and exits. The fixed wait used a persistent connection. The selection-based run used a new connection per wake and checked the icons before each tap. The readiness signal precedes that check.

| Interval | Fixed 900 ms | Active selection |
| --- | ---: | ---: |
| Unlock to first picture | 275.3 | 271.9 |
| Unlock to controls ready | 1,075.7 | 620.4 |
| First picture to controls ready | 798.3 | 348.3 |
| Benchmark image comparison | — | 25.9 |
| Tap to Camera JPEG | 228.6 | 234.5 |
| Exit to portrait JPEG | 185.0 | 187.1 |

The measured improvement is in the wait before input. We did not see a reduction in time from a sent command to a matching desktop picture.

### Fold7 over Wi-Fi

The same [instrumented Fold7 preview](bogdy-wake.md#fold7-over-router-wi-fi) and the packaged Bogdy plugin used the private router without ADB forwarding. Wireless ADB injected touches and read the app's timing log. Each wake had a host readiness check, a check for a matching Android portrait commit and a desktop icon comparison. The second ten pairs added a 900 ms pause. The app log matched all 40 tap traces and all 20 following stows. The preview was removed. Package paths and movie lists on both phones matched preflight. The REDMAGIC was locked.

| Median interval, ms | Fixed wait | Active selection |
| --- | ---: | ---: |
| Portrait commit to injected touch, first ten | 1,541.5 | 1,091 |
| Portrait commit to Camera commit, first ten | 1,802 | 1,353 |
| Portrait commit to Camera commit, second ten | 2,711.5 | 2,326 |
| Touch to Camera commit, all 20 | 263.5 | 264.5 |
| Touch to portrait commit, all 20 exits | 223.5 | 217.5 |

The time from first portrait commit to Camera commit includes the script's checks and ADB delays. This compares two automated runs. It is not a measure of human reaction or panel scanout. The 95th percentile Exit commit increased from 292 to 346 ms and the worst rose from 296 to 358 ms. Twenty observations cannot establish why. We still need longer sessions before drawing conclusions about slow exits.

The [paired timings](wake-selection-fold7.csv) are relative to the first tap in each run. The first wake precedes that tap, so its times are negative. Compare each row with the matching route in the [app events](wake-selection-traces.json) or [fixed-wait events](bogdy-wake-traces.json). Recompute the [response table](wake-selection-summary.csv) with `python3 scripts/benchmark/control_response.py docs/wake-selection-traces.json /tmp/selection-events.csv /tmp/selection-summary.csv`.

### Stock Vodka desktop results

On retry the identical plugin loaded. The [stock run](wake-selection-vodka.csv) completed 12 scheduled pairs and 10 immediate pairs. All 22 pre-tap samples showed the grid. For the last ten, median first-picture-to-ready time fell from 767.4 to 321.3 ms. The benchmark image comparison added a median 24.7 ms before each tap. Tap to Camera JPEG took 268.1 ms and Exit to portrait took 215.4 ms, compared with 265.7 and 219.8 ms in the [fixed-wait measurements](vodka-wake.csv).

Both final sessions rejected an early HTTP press and Select through the opening wait. Continuing the rejected contact until lift did not trigger a tap. We verified the original 108 save hashes and restored the isolated profiles. The local model service passed its health check after restart.

These short sessions used warm game profiles and a stationary game camera. Repeat the checks with more saves, different apps and interrupted launches. They do not qualify cold startup, moving video, native Windows, REDMAGIC, or the legacy source kit in game. The earlier [two-phone movement study](camera-pan.md) used a different plugin build.
