# Closing Camera on stock Vodka

The VISE plugin now returns to portrait on the first confirmed hidden Camera indicator after a Back press on that same camera screen. This removes two game ticks of waiting during a normal Exit. The plugin keeps the existing three-sample check for passive changes. It also keeps the two-sample check for entering Camera.

The change applies only after the game input queue dispatches Back. The request expires after 350 ms. A missing HUD reading, a stale screen ID or an expired request cannot trigger early confirmation. We still require a [matching picture](control-routes.md) for the new controls. The standalone source kit retains its own Back handling.

See the [follow-up double-Exit tests](camera-exit.md) for request handling before the key reaches the game.

## Where the time went

We instrumented two private builds on the same machine, starting with the previous plugin. Each ran in a separate game session on foot with one warmup pair followed by 12 desktop Camera and Exit pairs. The first comparison used the source at `dd7cee0`. The second included the new Exit handling. The probes followed each command from the plugin through game input, the HUD check, the matching GPU slot and the first published JPEG.

| Median interval in ms | Exit before | Exit after | Open before | Open after |
| --- | ---: | ---: | ---: | ---: |
| Handling command to dispatching key | 15.47 | 11.57 | 71.41 | 88.54 |
| Key to first changed HUD sample | 167.67 | 175.36 | 123.71 | 125.12 |
| HUD sample to screen ID change | 45.87 | 0.05 | 32.62 | 32.49 |
| Screen ID change to recording the selected copy | 18.75 | 15.97 | 18.44 | 27.78 |
| Copy to queue signal | 2.48 | 2.55 | 0.05 | 0.04 |
| Signal to worker selecting completed readback | 14.54 | 14.40 | 26.81 | 29.30 |
| Pixel conversion | 1.12 | 1.37 | 3.08 | 2.83 |
| JPEG encoding | 5.41 | 5.24 | 9.04 | 7.54 |
| Delivering JPEG to the local publisher | 0.14 | 0.11 | 0.13 | 0.11 |
| **Handling command to publication** | **276.56** | **230.19** | **283.67** | **300.84** |
| **Desktop send to first complete JPEG** | **279.31** | **232.32** | **286.15** | **303.28** |
| Longest desktop response | 302.50 | 254.14 | 321.63 | 334.15 |

The old Exit confirmation took 32.856–60.531 ms. The new interval was 27–82 microseconds across all 12 exits. The largest remaining interval runs from the key press to the game reporting a changed HUD. Camera opening was slower in the second desktop run. The difference in the median wait for input dispatch alone was 17 ms. That occurs before the new exit check. Two sessions in fixed order cannot isolate scene timing, game load or input sampling differences.

Each row uses paired timestamps from one clock. Medians need not add up to the median total. The desktop reference includes local transport and ends before decode. A second viewer confirmed the first JPEG for each of the 48 measured commands within 1.1 ms of the first viewer. Neither plugin probe reported a dropped timing event. The readback interval includes polling, and the HUD timestamp records the first sample available to the plugin. These measurements cannot establish GPU execution time, identify the origin of a game-thread stall or isolate the capture scheduler from the rendering cadence.

See the [numeric events](vodka-control.json.gz) and [reproduction instructions](../scripts/benchmark/README.md#vodka-camera-timing-inside-the-game).

## Fold7 with the packaged plugin

**Median tap to portrait draw fell from 290.5 to 249 ms.** The reduction was 41.5 ms, or 14.3%. All 20 exits had a matching portrait draw and commit before the automatic stow. Both sets improved, with draw medians of 293 to 243 ms and 284.5 to 264.5 ms. The longest exit still took a third of a second.

| Fold7 action | Taps | Median status | Median decoded | Draw median / p95 / max | Commit median / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Open before | 20 | 242 | 311.5 | 317 / 351 / 355 | 327.5 / 358 |
| Open after | 20 | 225 | 275 | 281.5 / 310 / 313 | 292.5 / 322 |
| Exit before | 20 | 234 | 286.5 | 290.5 / 330 / 373 | 293 / 331 |
| Exit after | 20 | 199 | 244 | 249 / 290 / 333 | 250.5 / 292 |

The table gives milliseconds from the Android input timestamp. The 19th of 20 sorted values is p95. Compare the [earlier routed run](control-routes.md) with the [new traces](vodka-exit-traces.json) and [summary](vodka-exit-summary.csv). Unlike the earlier [untagged baseline](control-response.md), both runs identify the returning portrait. A commit callback does not measure panel scanout. Opening moved in opposite directions in the desktop and handset comparisons. We cannot credit the Exit change for the faster handset openings.

### Conditions and limits

- December 29, 2026. Stock Vodka 0.9.0-rc.2 under Proton Experimental on Linux. The separate plugin timing builds had SHA-256 prefixes `61afd13d30caf2d4` and `cbe60319b90bbb21`. We verified the loaded VISE plugin in each process. The game started its own relay. Measurements went to RAM with the local model paused.
- The third launch loaded the packaged plugin (`fc59413c08d361a6`) without the internal timing probes. The previous packaged plugin was `8ffe715fcbca7b61`. The same instrumented Android build 51 preview (`08c7208d54a752bc`) ran on the Fold7 cover screen at 1080 × 2520. It paired securely on router Wi-Fi. Wireless ADB delivered taps and read timing events. No forward or reverse ports were in use.
- One pilot pair confirmed the controls. The current camera accepted a zero-motion look request and the old ID returned HTTP 409. We waited for the viewer to reconnect once during wake. All 40 measured taps matched the raw input, status, stage, draw and commit logs, including all 20 subsequent stow events. The independent viewer saw 1,756 timed Camera pictures and 33 portrait pictures for these transitions.
- The test preview was removed. We checked installed package paths and movie lists, restored the isolated profiles and plugins, verified 108 original save hashes and checked model health after restart.
- This test used the stationary game camera. It covers explicit Exit on a working camera route. It does not time a physical controller, interrupted recording, motion replay, the standalone runner, native Windows or REDMAGIC. The latter was locked. There was no change to PengVIn or the signed Android APK.
