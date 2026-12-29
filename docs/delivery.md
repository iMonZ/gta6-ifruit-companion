# Where did the video pause?

Open **Share to game → Last stream** after sharing a single moving app. For encrypted UDP on build 53 and an updated native relay, start with two measurements.

| Report line | Start and end | What it can tell you |
| --- | --- | --- |
| Relay feedback | Phone begins sending a picture → phone reads the corresponding acceptance | Includes sending, both network directions, desktop processing and waiting for Android to check the socket. |
| Game response gaps | Relay gets one successful game response → relay gets the next successful game response | Shows how regularly the game accepted pictures in each video burst, regardless of when the phone checked for replies. |

Each line counts delays **greater than 250 ms** and shows the longest. Feedback also reports a median and p95 over at most the most recent 256 timed replies. The worst events in the two lines may concern different pictures. A long wait for feedback does not establish a freeze. The game can also respond before that picture appears on the monitor.

## Reading the longest game response gap

The three details below the gap all refer to the same two accepted pictures. The first two intervals may include pictures that were skipped or rejected. The measurements overlap.

1. **Capture gap** compares Android's monotonic capture timestamps. This includes any time the source stayed still. Missing or rejected pictures can make this interval longer even if the source kept moving.
2. **Relay input gap** compares the times when the relay finished assembling the two pictures. It includes the effects of capture, encoding, upload, network delays and receiver scheduling. It cannot isolate radio latency.
3. **Assembly to game reply** measures how long the second picture took from assembly through the local game response. This includes waiting behind other work, handing the picture to the game and waiting for the response. It excludes the trip back to the handset.

The clocks never need a shared origin. Each interval uses one device's monotonic clock. Reported maxima refer to the latest received totals for each UDP burst. First pictures, pauses between bursts, JPEG, TCP, probes and refresh replies create no new interval. Two accepted pictures separated by a refresh within a burst still form an interval. If the last replies go missing, the tail can be absent. An older peer or a burst with only one accepted picture may provide no data. The app omits the section in that case.

## In-game repeat on build 53

The two phones took turns sharing the same [Parkrun replay](playback-charge.md). Each row covers one full upload session. The timing columns are in milliseconds. Feedback uses the latest 256 replies for its median and p95. Each count over 250 ms uses the full available history of that measurement. Sent counts are H.264 pictures alone.

| Game | Phone | Seconds | Sent | Feedback median / p95 | Slow / timed | Worst feedback | Long / measured gaps | Worst game gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | REDMAGIC | 145.4 | 3624 | 33.0 / 64.5 | 0 / 3620 | 168.1 | 0 / 3619 | 151.8 |
| PengVIn | Fold7 | 145.6 | 3634 | 31.9 / 37.1 | 0 / 3627 | 116.2 | 0 / 3626 | 176.8 |
| Vodka | Fold7 | 144.8 | 3615 | 31.8 / 37.0 | 0 / 3604 | 118.8 | 0 / 3603 | 199.2 |
| Vodka | REDMAGIC | 145.7 | 3631 | 32.4 / 65.0 | 0 / 3628 | 115.2 | 0 / 3627 | 103.8 |

### Corresponding picture pairs

The first four numeric columns are in milliseconds. The last column counts refresh replies across the session. The app does not count how many missing pictures or refreshes fell within a particular gap.

| Game | Phone | Game gap | Capture gap | Relay input gap | Assembly to game reply | Refreshes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | REDMAGIC | 151.8 | 150 | 151.9 | 3.7 | 4 |
| PengVIn | Fold7 | 176.8 | 165 | 177.3 | 3.8 | 4 |
| Vodka | Fold7 | 199.2 | 199 | 198.3 | 8.1 | 10 |
| Vodka | REDMAGIC | 103.8 | 51 | 103.2 | 4.3 | 0 |

We used the same isolated Linux game executables, save copies and phone models as the [build 52 comparison](playback-charge.md#what-we-compared). The packaged PengVIn plugin and stock Vodka VISE plugin have SHA-256 prefixes `3efb77dc6f0a0248` and `21e1378815ee2487`. The debug preview (`20b0986e5e4d9eb1`) used a separate application ID and signature. All 30 uncompressed entries compared by the [payload check](../scripts/handset_preview.py), including code and resources, matched the pinned build 53 APK (`081d38ea28d0ea4e`). That comparison excludes the manifest and signing metadata.

The selected app was the moving test grid. PengVIn received REDMAGIC first and Vodka received Fold7 first. Both phones used the router WLAN. REDMAGIC used USB instrumentation and Fold7 used wireless ADB. The scripts checked the foreground players, connection, game tile, brightness override, Wi-Fi routes and absence of ADB forwarding or reverse mappings at six points over 140 seconds per sender. A local observer was connected. Each game needed a second phone-open attempt after loading. Neither attempt was part of a timing window.

The replay clock advanced at every game screenshot. In this repeat none of the 14,479 timed acceptances or 14,475 measured game intervals exceeded 250 ms. These spot checks do not establish continuous display or rule out a shorter freeze. The 926.4 ms Fold7 wait on PengVIn in build 52 did not recur. One repetition with new diagnostics cannot prove that the issue has gone away.

The longest gap on each game occurred on Fold7. For those two pairs, input at the relay was already spaced 177.3 and 198.3 ms apart. Most of each interval had passed before the second picture was assembled. On REDMAGIC with Vodka, the capture interval was 51 ms and the input interval was 103.2 ms. That difference warrants checking encoder, send and reassembly timing together. It cannot distinguish those stages.

### Power and cleanup

We repeated the [paired playback procedure](playback-charge.md#reading-the-gauges). On Fold7 with PengVIn, the counter changed twice in local playback (8.8 mAh) and three times in sharing (13.2 mAh) over 120 seconds each. The difference is a single 4.4 mAh step. Both Fold7 **Last stream** reports measured 13.2 mAh across each full session. REDMAGIC's PengVIn report again had too few changes. On Vodka the REDMAGIC switched to USB power during capture. Both the test player and the app detected external power even though Android still reported discharging status. We excluded that battery window. The corresponding video trial includes this change in power state.

We removed both temporary apps on both phones. The original companion package paths, movie lists, three original plugin hashes and all 108 original save hashes matched. The local model service was paused for the games and passed a health check after restoration.

## Compatibility and cost

The Android app requests delivery timing with `X-iFruit-Delivery: 1` on the existing pinned TLS datagram offer. Only successful UDP picture replies to clients requesting the extension change length. A 54-byte encrypted reply replaces the 30-byte acceptance. At 25 accepted pictures per second this adds 600 bytes per second before network headers. The relay sends the same number of packets. Video, probes, refresh messages and the TCP fallback keep their existing formats.

The extra 24 bytes contain six unsigned big-endian 32-bit values. In order they are interval count, count above 250 ms, peak interval in microseconds rounded up, capture interval in milliseconds, relay input interval in microseconds and local assembly-to-response time in microseconds. All three details describe the pair at the peak. No image, wall-clock time, host address or device identifier is added. Each burst starts at zero. Later replies restore cumulative counts across missing intermediate replies. The phone checks the authenticated sequence before merging the increases into the session totals. These diagnostics do not steer bitrate, keyframe requests or transport selection.

## Reproducing the distinction

From the checkout, run the following after [packaging](releasing.md). Use Linux x86-64 with a JDK and `zbarimg`. The packaged test starts a disposable game endpoint and uses loopback only.

```bash
bash android/tests/run.sh
(cd pengvin/ifruit-companion/native && go test -race ./...)
python3 scripts/test-native.py --packaged
```

The [packaged fixture](../scripts/test-native.py) checks the pairing QR and certificate, then compiles the [Android sender test](../android/tests/transport/DeliveryTest.java) against the production TLS, UDP and reporting classes. The desktop test endpoint accepts a short synthetic unit without decoding it. Each session sends two pictures. These checks passed with the build 53 Linux relay.

| Injected delay before the second acknowledgement was read | Slow feedback | Game response gaps over 250 ms |
| --- | ---: | ---: |
| Wait 410 ms on the sender before reading a prompt reply | 1 of 2 | 0 of 1 |
| Hold the second game response for 320 ms | 1 of 2 | 1 of 1 |

The native tests cover old and new clients, a dropped dependent picture and exactly 250 ms. The Android tests cover a legacy acceptance, missing and duplicate replies, multiple bursts separated by TCP, the longest pair surviving a later burst, and frozen reports after Stop. These tests establish the distinction between the clocks. They cannot retrospectively resolve the [build 52 Fold7 wait](playback-charge.md#full-sharing-sessions).

### Signed APK upgrade

On a disposable Android 16 x86-64 emulator, the [sharing fixture](../android/tests/share_emulator.py) paired signed build 52 before updating in place to signed build 53. Secure polling resumed. Two single-app JPEG shares on a loopback fixture checked external power exclusion and report replacement. A restored pairing proposal was retired on normal launch. A fresh proposal still required confirmation and the paste field rejected malformed input. The emulator used a temporary TCP reverse mapping for its fixture. The four in-game sessions used router Wi-Fi without a tunnel. The signed upgrade check does not exercise UDP, physical screens or native Windows.
