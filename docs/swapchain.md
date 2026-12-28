# Vodka presentation limits during Android mirroring

The [build 44 repeat](queue-44.md) found no consistent advantage from reducing the runner limit. In the earlier experiment below, the runner limit alone gave the lowest observed median and p95 frame age on both phones. Keep the default launch settings for now. Each combination ran in just one game process, and the clock estimate can move by several milliseconds. Reducing Proton's limit as well lost the advantage on the desktop clock.

## Trying the runner limit on Linux

Close the game first. If you already use the project's Linux launcher with stock Vodka and VISE, try the following for one session from your launcher directory.

```sh
./Play-Vodka.sh --stock --runner-limit
```

The shortcut sets `LARP_PRESENT_MAX_INFLIGHT=1` and pins Proton to the reference value `VKD3D_SWAPCHAIN_LATENCY_FRAMES=3` for this run. It takes precedence over inherited values. To go back, close the game and use your usual command without the overrides. Leave the settings alone on runners without these controls. Both variables apply to the entire game. The plugin does not change them. The older `--one-present` option selects the combined profile and overrides the two variables.

## Test setup

The [earlier comparison](flight-video.md) changed two settings together while desktop load rose. This follow-up used the same stock Vodka executable and instrumented 0.9.0 plugin, relay and Android preview. We kept Android recovery enabled throughout. Each launch loaded the same isolated truck save with frame generation off. These were separate launches in the following order.

| Launch | `LARP_PRESENT_MAX_INFLIGHT` | `VKD3D_SWAPCHAIN_LATENCY_FRAMES` |
| --- | ---: | ---: |
| Reference | 0 | 3 |
| Runner limit only | 1 | 3 |
| Both limits | 1 | 2 |
| Proton limit only | 0 | 2 |

The desktop ran Proton Experimental and vkd3d-proton with a single queue. We checked the launch settings in each game process. We matched the creation and latency messages from the same process and thread for the two-buffer 3840 × 2160 game swapchain. The smaller 64 × 64 surfaces were excluded. The Proton log confirms the latency setting. The release runner does not report its live count of unfinished presents, so the runner column is the requested limit.

The in-game Android tile showed [25 fps moving Parkrun camera footage](camera-latency.md). Android used GPU projection, hardware AVC and automatic transport selection. Both phones and the PC stayed on the same Wi-Fi router. The REDMAGIC used USB ADB. The Fold7 used wireless ADB with buffered logs. We checked the WLAN routes, relay connections and empty ADB forwarding and reverse lists during the experiment. The desktop recorder wrote to RAM with the local model stopped.

Each launch used two 26-second windows per phone, with fresh single-app sharing consent for each. We reversed which phone ran first between launches. The sequence was Fold7, REDMAGIC, REDMAGIC, Fold7 for the reference and combined limits. For each single limit the order was REDMAGIC, Fold7, Fold7, REDMAGIC. Each set of four shares used one game process. Repeating a share within a launch does not measure launch-to-launch variation.

## Reading the measurements

- Frame age runs from the timestamp drawn on the phone to the midpoint of a 1920 × 1080 desktop observation. The recorder samples a strip of the game image and matches it against recorded encoder input. Repeated observations of the same picture count toward age. This includes compositor and recording delays. It excludes physical display scanout.
- The relay-to-first-observation interval starts when the encrypted datagrams have been reassembled on the PC. It ends at the first matched desktop sample for a unique replay stamp. It excludes capture, encoding and transport to the PC. This measure uses only the desktop clock.
- The GPU probe measures submission to the start of the texture copy after clock calibration. The native frame interval comes from the runner's hitch log with a 1 ms threshold. The probes measure different stages and can overlap.
- CPU and I/O pressure give the percentage of wall time with at least one task stalled system-wide. Bandwidth covers received UDP packet bytes plus the change in received TCP bytes, excluding Wi-Fi overhead.
- Each figure in the comparison table gives equal weight to the two per-run statistics. For example, the reported p95 is the mean of the two p95s. The [individual windows](swapchain-runs.csv) retain sample counts, coverage, clock round trips, pressure, refreshes, callback gaps and host timings.
- This experiment does not measure touch response, handset energy consumption or live camera sensor latency. It does not measure the cost of sharing against an idle game.

## Moving footage

All 16 windows used encrypted UDP for motion. Across 416 seconds the recorder matched 18,997 of 19,017 desktop observations. None of the matched samples exceeded 250 ms. There were two refresh requests across 10,403 UDP pictures. This gives little evidence about recovery during a sustained outage.

Times are in milliseconds. Pairs give median / p95. The GPU column gives median submission to copy start. CPU and I/O are percentages. Rate is received Mbit/s.

| Phone | Setting | Frame age | Relay to first observation | GPU | Native frame | CPU / I/O | Rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Reference | 110.8 / 139.5 | 66.6 / 87.6 | 16.9 | 25.0 / 27.2 | 3.8 / 1.1 | 1.76 |
| Fold7 | Runner only | 100.2 / 128.5 | 63.6 / 82.0 | 15.8 | 23.2 / 25.4 | 4.1 / 2.6 | 1.80 |
| Fold7 | Both | 110.4 / 142.2 | 67.5 / 89.9 | 16.6 | 25.7 / 28.9 | 3.9 / 3.9 | 1.79 |
| Fold7 | Proton only | 104.4 / 133.9 | 66.7 / 89.0 | 15.8 | 25.0 / 27.6 | 3.6 / 4.2 | 1.78 |
| REDMAGIC | Reference | 135.0 / 168.9 | 66.6 / 89.9 | 16.9 | 25.1 / 27.5 | 3.9 / 2.8 | 1.57 |
| REDMAGIC | Runner only | 125.6 / 159.2 | 62.9 / 84.9 | 14.9 | 23.2 / 25.8 | 3.8 / 1.7 | 1.62 |
| REDMAGIC | Both | 133.3 / 166.8 | 67.9 / 87.0 | 17.5 | 25.3 / 27.9 | 3.9 / 5.8 | 1.71 |
| REDMAGIC | Proton only | 134.8 / 171.5 | 67.4 / 90.0 | 16.6 | 25.3 / 28.3 | 4.1 / 6.7 | 1.72 |

The runner-only launch improved median relay-to-observation time by 3.0 ms on Fold7 and 3.7 ms on REDMAGIC. That comparison involved 9,023 unambiguous first observations across the four launches. The larger apparent frame-age changes of 10.6 and 9.4 ms include phone clock uncertainty. Even the shortest round trip in each window ranged from 23.2 to 36.7 ms across windows. Phone uptime also has 10 ms granularity. The experiment cannot assign the entire age difference to presentation.

## Loading and game-thread gaps

Only one gap between 16,826 measured gameplay callbacks exceeded 50 ms. In the second Fold7 window with both limits, a picture arrived during the 70.8 ms gap. The preceding callback took 167 µs. The thread ID changed across the gap, so subtracting the two thread CPU counters would be invalid.

Two of 16,831 native frames exceeded 50 ms. Both came from Fold7 sessions with both limits.

- A 124.1 ms frame ended 5.3 ms into the first window, before its first measured callback. Most of that frame lies outside the observation window.
- A 61.7 ms frame overlapped the first 28.4 ms of the 70.8 ms callback gap. That is 40% of the gap, below the [50% threshold](../scripts/benchmark/stalls.py) used for the overlap count in the CSV. Present took 0.2 ms. The log also reported 49.9 ms in `thin_wait`. The reported work counters can exceed the frame interval.

The longest callback body took 5.34 ms and the longest reported Present took 8.0 ms. This run did not reproduce the frequent gameplay stalls in the earlier high-load sessions. These timings alone cannot identify a blocking lock or thread.

The first isolated launch stopped updating before swapchain creation and never opened the relay. We stopped it and started a fresh session. Its cause is unresolved and it contributed no measurements.

In the four successful launches, the largest gap between VISE callbacks started 132–134 ms after the first callback. These gaps lasted **0.93–1.48 seconds**. The preceding companion callback used 31–52 µs. The runner logged 56–89 native frames ending inside each gap, none longer than 20.8 ms. A missing callback during this loading phase did not mean the entire display stopped updating. The measurements cannot identify which part of the game withheld callbacks.

The slowest native frames occurred separately. The table covers [the first 45 seconds of callbacks](swapchain-loading.csv) after each game reached the script hook. Durations are in milliseconds. The runner's work categories can overlap.

| Launch | Longest callback gap | Native frames ending in that gap | Slowest native frame | Present in that frame | Preparation | Pre-preparation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference | 1082.2 | 65 | 388.8 | 0.0 | 373.4 | 0.2 |
| Runner limit only | 934.0 | 56 | 156.7 | 0.3 | 140.4 | 0.2 |
| Both limits | 1483.1 | 89 | 521.1 | 0.1 | 507.1 | 0.2 |
| Proton limit only | 1050.1 | 63 | 664.1 | 203.1 | 14.4 | 430.9 |

Three of the four slowest frames spent most of their reported interval in preparation. The fourth spent significant time in both pre-preparation and Present. A background backup was active during the final two launches. We waited for I/O pressure to ease before measuring motion. The launch timings include loading under that additional disk activity. One launch per setting cannot establish a startup performance ranking.

## Reproducing the comparison

The [numeric input](swapchain-input.json.gz) and [analysis instructions](../scripts/benchmark/README.md#independent-vodka-presentation-settings) reproduce the window table and [differences at each setting](swapchain-effects.csv). The [launcher](../vodka/launch/Play-Vodka.sh) forwards each presentation variable through its Steam host service independently. The existing `--one-present` shortcut sets both limits. No options are written to the user's profile.

The benchmark launched the private Proton prefix directly. A separate launcher check used a disposable ViceLauncher stand-in through the real systemd user service. It exercised default settings, each override on its own, explicit zero and both shortcuts. It did not run through the Steam UI.
