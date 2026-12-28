# Fold7 packet bunching with USB-only instrumentation

**Use USB for benchmark telemetry. Keep video on Wi-Fi.** On the same router, long UDP arrival gaps fell from 383 to 1 over four 120-second runs in each campaign. The earlier [wireless ADB measurements](ram-wifi.md) remain valid observations of that setup. Their TCP advantage on Fold7 did not consistently carry over. Keep encrypted UDP selectable and TCP available as the default and fallback.

## Repeat runs

Each cell shows first / second in chronological order, in milliseconds unless otherwise marked. Age starts at the replay timestamp and includes repeat observations of a picture. Output starts at the hardware encoder output and ends at the first desktop observation of a matched picture. Desktop is the HUD or window-title frame time.

| Game | Video | Age p50 | Age p95 | Age p99 | Oldest | Output p50 | Desktop p50 | Mbit/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | TCP | 126 / 130 | 170 / 175 | 213 / 249 | 396 / 530 | 52 / 53 | 17.0 / 17.1 | 2.15 / 2.14 |
| PengVIn | UDP | 126 / 128 | 161 / 164 | 177 / 177 | 256 / 265 | 53 / 58 | 17.8 / 16.7 | 2.20 / 2.20 |
| Vodka | TCP | 163 / 168 | 205 / 210 | 230 / 230 | 288 / 310 | 84 / 89 | 29.5 / 29.2 | 2.19 / 2.18 |
| Vodka | UDP | 155 / 180 | 197 / 223 | 218 / 242 | 252 / 269 | 92 / 84 | 30.9 / 29.2 | 2.21 / 2.20 |

PengVIn saw a smaller tail on UDP. Both TCP runs had slightly shorter median output-to-observation intervals. Vodka's UDP p95 was lower in the first pair and higher in the second. The second UDP window had no arrival gap over 100 ms despite higher p95 age. A transport change alone cannot account for all the variation. Small differences are within the scale of the clock and capture uncertainty.

## Did packets still arrive in bursts?

Each cell compares wireless ADB → USB-only ADB. Counts sum two windows per game and protocol. Both sets used RAM recording and direct Wi-Fi video.

| Measurement | PengVIn | Vodka |
| --- | ---: | ---: |
| UDP fragment arrival gaps >100 ms | 185 → 1 | 198 → 0 |
| Bunched UDP picture pairs | 591 / 5,887 → 9 / 5,949 | 634 / 5,906 → 2 / 5,954 |
| UDP refresh replies | 390 → 5 | 456 → 0 |
| TCP picture completion gaps >100 ms | 326 → 69 | 321 → 7 |

The [spacing check](../scripts/benchmark/bunching.py) matches adjacent UDP picture numbers. It compares the time between starts of the phone's two send calls with the time between the first authenticated fragments' Linux receive timestamps. Each interval uses a single clock. Of pictures started at least 20 ms apart, **1,225 / 11,793 (10.39%)** arrived within 10 ms of the preceding picture in the earlier runs. This time **11 / 11,903 (0.09%)** did. These thresholds describe shorter bursts independently of the 100 ms stall threshold. The phone timestamps precede encryption and socket writes. Kernel timestamps can follow driver buffering. The test cannot localize the delay to a particular radio or queue.

The one gap of 151.916 ms in the new data occurred 28.52 seconds into PengVIn's second UDP window. The phone logged three write completions during the gap. Across all 115,867 UDP fragments, the longest kernel-to-reader delay was 6.487 ms. TCP measurements use completed bodies, including late rejections. They include flow control and sender pacing and should be compared only with other TCP windows.

Desktop-to-router p95 RTT fell from 50–71 ms in the earlier Fold7 runs to 2.4–38.3 ms, and Fold7-to-router p95 fell from 23–50 ms to 5.9–9.2 ms. Wireless ADB was a plausible contributor to the previous results. The trials were separated in time, and the USB cable also changes handset power conditions. There was no randomized ADB crossover, wired desktop or completed hotspot control. These results cannot prove that wireless debugging caused the stalls.

## Conditions and limitations

- A physical Fold7 ran the same timestamped [Parkrun moving footage](camera-latency.md) at 25 fps with hardware H.264 and the 0.9.0 test builds. Each game ran four two-minute windows at 1920 × 1080. PengVIn ran TCP, UDP, UDP, TCP. Vodka reversed that order. Every window used its requested transport throughout. Each preflight checked USB identity, wireless debugging off, empty forwarding and reverse lists, the phone route over wlan0 and the relay peer. Both endpoints used the existing Wi-Fi network, observed at 6935 MHz. No Ethernet cable or mobile data was used for video.
- Between the games, Wi-Fi Direct negotiation on 5745 MHz triggered an Intel Wi-Fi firmware restart. The desktop rejoined the router. The temporary profile was removed. No timed samples were collected during that attempt, and the remaining tests stayed on the router.
- Two Vodka startups lost graphics context before recording. The second involved a full GPU reset. Available memory recovered, the isolated compositor was restarted and all four timed Vodka runs used Proton with `VKD3D_CONFIG=single_queue` and direct D3D12 presentation. The earlier Vodka measurements used the default queue configuration. The driver restart, host load and queue option complicate comparisons across campaigns. The submit probe recorded 15,572 texture submissions, 2,570 of which saw a newer revision after command recording.
- The reader matched 37,359 of 39,717 observations to encoder timestamps. Coverage was 84.81–86.65% on PengVIn and 98.86–99.91% on Vodka. The fastest of six clock probes took 18–22 ms per window. In the second PengVIn TCP window, the capture loop paused for 633 ms at about 80 seconds, so its observed maximum may miss an older frame. The recorder's sample ceiling was raised to 8,500 for the last three Vodka windows without changing sampling cadence. Results exclude sensor capture, touch, physical scanout and battery drain.
- The temporary test apps and isolated game sessions were removed or stopped. Wireless debugging was restored to its original setting. No production transport defaults or user game profiles changed.

[Per-run results](fold7-usb-wifi.csv) · [Receiver and ping statistics](fold7-usb-receiver.csv) · [Individual stalls](fold7-usb-events.csv) · [Picture spacing](fold7-usb-bunching.csv)
