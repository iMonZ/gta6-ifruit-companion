# Android touch response on the in-game phone

This measures how soon an Android touch changes the picture inside the game. The [frame-age study](swapchain.md) instead measures the age of a replay picture at each desktop sample. A frame-age sample can include the same picture several times. Each touch contributes at most one response here.

See [native companion controls](control-response.md) for the return path from a tap on Android through the game and back to Android.

## Results

All **192 taps** were confirmed on the desktop. The decoder rejected seven of 8,497 samples. All seven were in the second REDMAGIC window on PengVIn. Each row below pools 48 distinct touches across two shares. Times are in milliseconds. The draw column ends when the Android test view issues the marker draw. It excludes the rest of Android composition, capture, encoding, transport and desktop rendering.

| Game | Phone | Touch to first observation, median / p95 | Longest | Touch to draw, median / p95 | Median sampling interval endpoints |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 101.7 / 131.9 | 140.1 | 6.0 / 10.0 | 67.7–116.4 |
| PengVIn | REDMAGIC | 118.1 / 149.7 | 157.0 | 9.5 / 22.0 | 82.8–130.3 |
| Vodka | Fold7 | 109.2 / 129.3 | 135.9 | 6.0 / 10.0 | 73.0–126.6 |
| Vodka | REDMAGIC | 118.9 / 159.2 | 164.7 | 9.5 / 19.7 | 86.9–132.3 |

The last column shows the median of the lower endpoints and the median of the upper endpoints from the per-touch sampling intervals described below. These are not statistical confidence intervals. Median grab durations across windows ranged from 15.4 to 28.6 ms. The phone clock spans ranged from 2.4 to 8.0 ms. The observed differences between runners fall well within the sampling uncertainty.

On each game the median Android event reached the test view in 1 ms on both phones. The draw followed later on REDMAGIC. That difference accounts for only part of the observed delay. The remaining path bundles multiple operations with the desktop sampling delay. The data do not identify which stage caused the longer tail.

### Session checks

These figures come from **Last stream** on the handset. The rate is average payload Mbit/s over the full sharing session, including setup pictures and warm-up. The picture count covers encrypted UDP H.264. The response percentiles above use only the taps during active motion.

| Game | Phone | Seconds, first / second | H.264 pictures, first / second | Rate, first / second |
| --- | --- | ---: | ---: | ---: |
| PengVIn | Fold7 | 25.7 / 25.3 | 657 / 643 | 1.84 / 1.82 |
| PengVIn | REDMAGIC | 26.1 / 26.2 | 655 / 661 | 1.80 / 1.74 |
| Vodka | Fold7 | 25.1 / 25.5 | 641 / 650 | 1.85 / 1.84 |
| Vodka | REDMAGIC | 43.6 / 26.0 | 1095 / 655 | 1.74 / 1.79 |

## What was tested

- The packaged v1.0.0 PengVIn plugin, stock Vodka VISE plugin and native Linux relay ran in isolated gameplay sessions. The handset used the build 31 preview with matching Android application sources and a separate package name and signature. The measurement code ran in the separate [test grid](../android/tests/share-grid/GridActivity.java). The installed companion apps were left in place.
- Both phones and the PC used the existing Wi-Fi router. We checked wireless routing, established connections and empty ADB forward and reverse lists. REDMAGIC used USB debugging. Fold7 used wireless debugging. The desktop captured game strips to private RAM with the local model paused.
- PengVIn and Vodka ran with frame generation off. Vodka used the [runner limit](swapchain.md), confirmed in the live process. We used one launch per game and two fresh single-app shares per phone. PengVIn ran Fold7, REDMAGIC, REDMAGIC, Fold7. Vodka reversed that order. These were different gameplay scenes. The results do not isolate a difference between game engines.
- Each share used Auto, hardware H.264 and the same [moving 25 fps Parkrun replay](camera-latency.md). The Android [Last stream](stream-report.md) report confirmed encrypted UDP video. Each measured window included 24 taps, spaced about 0.8 s apart. The first Vodka REDMAGIC share had extra warm-up because the private display setup replaced the recorder's device selector. We corrected it before sending any taps.
- A separate PengVIn REDMAGIC pilot exposed missed symbols with the old replay reader. Its 24 taps are excluded. The new reader locates the high-contrast band and both colored edges. It favors small perspective corrections so adjacent cells do not masquerade as clean samples. We adjusted the reader on the first Fold7 recording and applied the same version to all eight retained windows.

## How to interpret a response

1. A device-local shell loop checked the foreground window before sending each Android tap into the grid. Timing starts at the Android motion event's touch-down timestamp. It excludes starting the command and the time a physical digitizer would take to detect contact. The test app converts uptime to elapsed time at dispatch. It logs the first draw containing the new marker. The replay continues moving behind the marker.
2. The 32-cell code changes on every touch. Each valid code differs from all others in at least 12 cells. The reader checks each cell against the observed brightness midpoint. It requires a minimum contrast margin of 25, an exact code match and two consecutive desktop sightings. It timestamps the first of the pair. Unconfirmed taps stay in the denominator. The recording must begin with a confirmed untouched marker.
3. For each of 32 probes before and 32 after a window, the phone returns its elapsed clock in 10 ms ticks. Each reading constrains the clock offset between the desktop request and reply. The analysis intersects the constraints within each survey and takes the midpoint of the span covering both surveys. This avoids assuming identical request and reply delays. The estimate assumes stable clocks between surveys.
4. The reported time ends at the midpoint of the first matching compositor grab. The exact transition can lie between observations. The event table also gives an interval from the start of the last legible preceding grab through the end of the first confirmed new one, including the clock offset range and a 2 ms allowance for Android timestamp conversion. This is a sampling interval under the stated assumptions. It does not predict panel scanout.

These measurements apply to Android-to-game sharing. They exclude phone glass contact, physical display scanout, camera sensor delay, game-menu commands sent from the companion and battery consumption. The two short windows per device do not establish long-session reliability.

[Reproduce the measurements](../scripts/benchmark/README.md#android-touch-to-desktop) from the [numeric input](touch-input.json.gz), [individual events](touch-events.csv) and [per-window results](touch-runs.csv). No captured images or pairing material are included.
