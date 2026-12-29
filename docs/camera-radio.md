# Camera Pro and Android low-latency Wi-Fi

**The two viewfinders often fell behind together.** In 12 paired baseline windows both phones showed pictures older than 250 ms for an average of 37.1% of the time. If the delays on each phone occurred independently within each window, the expected overlap was 19.3%. We saw the same pattern with three different delivery changes.

The Android low-latency request did not consistently improve either the preview or the saved recordings. We left the app unchanged. This test used a replay of moving Vodka pictures with two simultaneous viewers. A [follow-up with one and two phones](camera-path.md) checked router timing with the normal Android Wi-Fi setting. The lock still needs separate confirmation for a single phone, live gameplay and other networks.

## Android comparison

Each row summarizes four recordings. Age starts at the replay deadline and ends at decoder handoff, including the time a picture remains the latest available. The age columns are means of the four per-window statistics.

| Device | Wi-Fi request | Median age | Age p95 | Time over 250 ms old | Saved fps | Gaps over 250 ms | Extra hold time |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Off | 203 ms | 951 ms | 45.03% | 15.40 | 40 | 10.47% |
| Fold7 | On | 253 ms | 1,031 ms | 50.27% | 14.34 | 56 | 14.50% |
| REDMAGIC | Off | 200 ms | 794 ms | 43.95% | 16.16 | 38 | 8.68% |
| REDMAGIC | On | 208 ms | 808 ms | 44.79% | 15.70 | 39 | 10.34% |

With the request active, Fold7 spent more time showing old pictures in all four adjacent comparisons, though two differences were below one percentage point. REDMAGIC improved in one pair and worsened in three. The smallest round trips in each set of clock probes ranged from 20.32 to 43.70 ms. Before and after estimates differed by up to 18.95 ms. Small differences can reflect clock alignment and trial variation.

All 16 recordings matched the hashes calculated on the phones. FFmpeg decoded all 5,464 frames over 354.98 seconds. There were no recording queue overflows. The longest read took 956 ms and the longest interval before the next read was 13.74 ms.

## How often the phones fell behind together

We aligned the decoder handoffs to the desktop clock and checked both phones every 10 ms. At each sample, a phone counts as behind if its latest picture is more than 250 ms old. We calculated the fraction of time both were behind together, then compared that with the product of the two individual fractions in that same window. This keeps each window's different level of congestion in the comparison.

| Experiment | Condition | Both behind | Expected if independent |
| --- | --- | ---: | ---: |
| [Traffic class](camera-class.md) | Default | 36.58% | 19.11% |
| Traffic class | CS4 | 39.72% | 23.84% |
| [Packet pacing](camera-kernel.md) | Default | 37.22% | 18.85% |
| Packet pacing | Rate and unsent limits | 53.85% | 37.30% |
| Wi-Fi request | Off | 37.36% | 19.95% |
| Wi-Fi request | On | 41.10% | 22.72% |

Each row averages four windows. In [all 24 windows](camera-overlap.csv), measured overlap exceeded the independent estimate by 14.26 to 20.60 percentage points. Shifting one timeline by up to 40 ms in either direction in 10 ms steps left at least 12.64 points of excess overlap. This is a sensitivity check. It cannot eliminate clock bias or establish the cause. Consecutive samples of a held picture are related, so these percentages do not represent independent trials.

The phones shared a source, desktop, radio path to the router and recording schedule. The Fold7 also had wireless debugging active. A common delay can originate anywhere along that path. The overlap argues for changing one shared factor at a time in the next comparison.

## Desktop observations

Desktop Wi-Fi power saving reported off during the test. We collected [interface counter deltas](camera-radio-desktop.csv) at about 126 ms intervals during the last three complete windows only, starting the observer near the end of the fifth window. These Linux station statistics include other traffic on the same interface. They cannot be matched to individual camera packets.

| Window | Request | TX packet delta | TX retry delta | TX failures | Beacon losses |
| --- | --- | ---: | ---: | ---: | ---: |
| 6 | Off | 2,414 | 313 | 0 | 0 |
| 7 | Off | 2,409 | 290 | 0 | 0 |
| 8 | On | 2,068 | 250 | 0 | 0 |

The sampled transmit link rate ranged from 1,297 to 1,441 Mbit/s. A high link rate and zero reported failures can coexist with queueing and retries. There is no evidence here to attribute a specific stall to a dropped radio packet.

## How we tested the phone's Wi-Fi request

The packaged Linux relay served the same [300 native Vodka pictures](camera-class.md#controlled-replay) over pinned HTTPS at 44 Hz. Both phones and the desktop used router Wi-Fi with no ADB port forwarding or reverse mappings. Fold7 used wireless debugging, REDMAGIC USB. Each pair used a new relay process, source fixture and app processes. We recorded in order A B B A B A A B. A used the ordinary Android behavior and B requested low latency. There was no kernel pacing or traffic class override.

The temporary build added a Wi-Fi request and timing logs to the build 51 app. It used a separate package and the [Wi-Fi lock permission](https://developer.android.com/reference/android/net/wifi/WifiManager.WifiLock). For B we requested [Android's low-latency Wi-Fi mode](https://developer.android.com/reference/android/net/wifi/WifiManager#WIFI_MODE_FULL_LOW_LATENCY) while the game camera was open with the app in front and the screen on. The request can cost power. We did not measure battery use. A successful request does not show what the radio firmware did.

The preview logged the requested and held state on camera entry. We verified that each recording stayed in one process, with no additional activation or exit before Stop. Taking the app out of the foreground after each recording produced a release log with no lock held. We removed all test recordings and both temporary installations. The previous package paths and movie lists matched the initial checks. The release app gained no additional permission or Wi-Fi setting.

The timing endpoints, thumbnail comparisons and extra hold time use the [traffic class study's definitions](camera-class.md#what-the-phones-received). The tests measure decoder handoff and recorded pictures. Live game rendering, physical display scanout and the Android-to-game video stream are outside this comparison.

[Per-clip measurements](camera-radio.csv) · [Relative traces](camera-radio.json.gz) · [Reproduction instructions](../scripts/benchmark/README.md#android-wi-fi-mode)
