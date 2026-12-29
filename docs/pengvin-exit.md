# Why PengVIn Camera sometimes takes longer to close

**Buffer reuse reduced the longest waits in this REDMAGIC Wi-Fi test.** On the same executable, the 95th percentile for closing Camera fell from 507 ms with reuse disabled to 289 ms with it enabled. The median changed by only 3.5 ms. The biggest difference was how often the game paused while Camera was open.

Use the [optional renderer helper](guide.md#optional-renderer-helper) on compatible PengVIn builds. Its read-only `status` command checks the installed patch and the executable selected for the next launch. On this machine the installed mod lacked the patch and the selected executable lacked its markers. The test builds stayed separate.

## Three launches on December 29, 2026

| Renderer | Android draw median / p95 / max | Draw over 400 ms | Desktop receipt median / p95 | Camera sessions with gaps | Gaps over 100 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 271.5 / 681 / 832 | 3 | 248.0 / 627.1 | 17 | 41 |
| Reuse | 260 / 289 / 325 | 0 | 233.7 / 255.1 | 0 | 0 |
| Disabled | 263.5 / 507 / 538 | 2 | 234.4 / 488.0 | 13 | 29 |

All times are milliseconds. Each row covers 20 exits. The p95 is the 19th sorted value. Desktop receipt means the first complete local JPEG matching the portrait route.

The original run only had pressure sampling for its second set. The following table compares second sets only, ten Camera activations each.

| Renderer | Sampled time (s) | Memory pressure (ms) | I/O pressure (ms) | Gaps over 100 ms | Android draw median (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 20.74 | 3734.8 | 34.1 | 22 | 292 |
| Reuse | 20.45 | 11.6 | 15.8 | 0 | 262.5 |
| Disabled | 21.51 | 3088.7 | 21.6 | 24 | 282.5 |

The game showed more memory pressure in both runs without reuse. The [earlier allocation study](camera-readback.md) measured allocation waits directly. Together these results support keeping reuse available. All three launches ran in the order shown. Memory pressure varied during the runs and we did not randomize or repeat the launch order. The result does not predict an individual exit or establish a general Wi-Fi improvement.

## What the slow exits showed

The [REDMAGIC study](control-redmagic.md) found slow exits on PengVIn. This follow-up added timestamps inside the mod. In the first run, three of 20 exits took more than 400 ms to draw.

| Tap | Touch to request | Validation to Back | Back held | Longest overlapping tick gap | Mode change to published portrait | Android draw |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 21.5 | 50.7 | 507.8 | 431.4 | 15.6 | 681 |
| 14 | 21.7 | 306.0 | 134.6 | 308.9 | 5.6 | 533 |
| 18 | 19.1 | 575.3 | 133.2 | 617.2 | 15.4 | 832 |

All times are milliseconds. On tap 18 the request reached the mod in about 19 ms. The game took another 575 ms to press Back. On tap 12 Back stayed down for 508 ms despite a requested 130 ms hold. In both cases the first portrait was published within 17 ms of the mod detecting the switch out of Camera.

With reuse disabled on the rebuilt executable, taps 30 and 36 took 507 and 538 ms to draw. On tap 30 the mod detected the change 293 ms after releasing Back. On tap 36 it held Back for 427 ms. The two cases differ even though both reached the mod within 18 ms of the Android event by the clock estimate. The largest offset and timestamp uncertainty across this study was ±2.70 ms.

A tick gap spans consecutive entries into the companion's game callback. It can start before the request, extend past publication or overlap a hold. Do not add it to the other columns. The trace cannot say which function or thread blocked the next tick. It also cannot resolve the separate post-status delay seen in the earlier study.

## How to reproduce it

Each of three PengVIn 0.3.3 launches used a separate copy of the same story save, a private 1920 × 1080 display, frame generation off and the same packaged relay. The local model was paused during each game. We left the vehicle and ran an unmeasured Camera warmup. Each launch then had two sets of ten open/exit pairs with the same instrumented companion plugin (SHA-256 prefix `b51086c701925df0`). The plugin sent timestamps to a bounded queue and a separate thread wrote to RAM. All 120 measured taps matched a desktop return, an Android draw and a commit. No probe events were reported lost. Twice the home grid check caught a different menu before input. We stowed and reopened the game phone and verified the icon before continuing.

1. **Original** used a copy of the selected launcher executable (`2573eecd884db326`). Its renderer already had earlier companion changes. It lacked the camera reuse patch.
2. **Reuse** used a private rebuild of the same launcher source with the [camera patch](../pengvin/ifruit-companion/pengvin-camera-readback.patch) applied (`b0231452e61a48be`). The renderer logged 20 allocations and 1,028 reuses across the 20 measured activations after warmup.
3. **Disabled** used that same rebuilt executable with `IFRUIT_CAMERA_READBACK=0`. We compared the two executable files byte for byte and checked the setting on the title process.

The REDMAGIC 9 Pro ran a separately signed Android build 57 preview. Game and handset connected through router Wi-Fi with no ADB forwards or reverse mappings. USB carried the test commands and clock probes. [Clock alignment and route checks](control-redmagic.md#desktop-timing-and-uncertainty) follow the earlier study. Android draw runs from the injected touch timestamp to the app drawing the matching portrait. It excludes physical touch detection, panel scanout and pixel response. The desktop subscriber and Android can receive different JPEGs on the same route.

We counted complete gaps over 100 ms between consecutive game callbacks during each Camera activation, from the mod's Camera mode change to its portrait mode change. A separate sampler read cumulative Linux memory and I/O pressure for the game's cgroup approximately every 20 ms. Each window runs from the last sample before Camera opened to the first sample after portrait returned. We reject endpoints more than 75 ms away. A pressure total measures time when at least one task waited for the resource. It does not assign the wait to a specific thread or allocation.

## Package check

Two builds of the PengVIn Linux archive were byte-identical. In a disposable launcher profile the packaged helper detected the installed patch with both executables and found the binary markers only in the rebuilt one. The installer upgraded and rolled back to the previous local archive with matching files. The release plugin and APK were unchanged. Gameplay used the private timing plugin and Android preview.

[Reproduce the analysis](../scripts/benchmark/README.md#pengvin-camera-exits) · [Original table](pengvin-exit-original.csv) and [trace](pengvin-exit-original.json.gz) · [Reuse table](pengvin-exit-reuse.csv) and [trace](pengvin-exit-reuse.json.gz) · [Disabled table](pengvin-exit-disabled.csv) and [trace](pengvin-exit-disabled.json.gz)
