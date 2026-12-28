# Repeated in-game Wi-Fi tests with RAM recording

The [USB-only Fold7 follow-up](fold7-usb.md) showed substantially less packet bunching and different relative results. Treat the recommendation below as specific to the original test conditions.

**Use TCP on Fold7 and try encrypted UDP on REDMAGIC.** Every repeat on both ports favored that choice on 95th-percentile frame age. Keep TCP as the general default and fallback. Two runs per case on one network give too little evidence for automatic selection by phone model.

The 0.9.0 preview at `09b8155` completed 16 two-minute windows, totaling 32 minutes. All eight encrypted UDP sessions stayed on UDP. All eight TCP sessions used TCP. We changed the benchmarking tools and added timing probes to the test builds. Production streaming and recovery settings stayed the same.

## First and second runs

Each cell gives the first / second result in chronological order, rounded independently. Time columns use milliseconds. **Age** starts when the phone draws the replay timestamp and includes repeated desktop observations of the same picture. **Output** starts at hardware encoder output and ends at the first matched desktop observation. **Desktop** is the game's reported frame time. Mbit/s counts received TLS bytes plus encrypted datagram payloads. See [unrounded results and coverage](ram-090-wifi.csv).

| Port | Phone | Video | Output p50 | Age p50 | Age p95 | Age p99 | Worst age | Desktop p50 | Mbit/s |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | TCP | 57 / 62 | 140 / 144 | 217 / 217 | 274 / 274 | 367 / 481 | 16.8 / 17.1 | 1.95 / 1.98 |
| PengVIn | Fold7 | UDP | 56 / 63 | 169 / 145 | 264 / 238 | 348 / 306 | 486 / 508 | 17.4 / 17.0 | 2.26 / 2.26 |
| PengVIn | REDMAGIC | TCP | 61 / 63 | 154 / 149 | 204 / 191 | 393 / 255 | 923 / 667 | 16.8 / 17.5 | 2.23 / 2.25 |
| PengVIn | REDMAGIC | UDP | 61 / 62 | 148 / 151 | 187 / 188 | 203 / 205 | 274 / 229 | 17.1 / 16.8 | 2.29 / 2.29 |
| Vodka | Fold7 | TCP | 72 / 83 | 154 / 166 | 232 / 246 | 291 / 372 | 424 / 773 | 28.6 / 28.5 | 1.98 / 1.97 |
| Vodka | Fold7 | UDP | 76 / 82 | 173 / 161 | 269 / 266 | 361 / 341 | 593 / 471 | 28.3 / 28.8 | 2.28 / 2.29 |
| Vodka | REDMAGIC | TCP | 78 / 83 | 174 / 167 | 224 / 209 | 464 / 308 | 913 / 695 | 27.6 / 28.6 | 2.25 / 2.26 |
| Vodka | REDMAGIC | UDP | 77 / 76 | 160 / 165 | 201 / 203 | 219 / 220 | 252 / 237 | 28.2 / 28.2 | 2.29 / 2.29 |

The clearest REDMAGIC improvement was fewer very old frames. Its worst observed frame on UDP across both ports was 274 ms. Each TCP run had a frame between 667 and 923 ms old. Median output times were much closer. Fold7 used more bandwidth on UDP and its worst individual sample varied enough that the Vodka result changed direction between repetitions. Fold7's TCP p95 advantage held in both ports.

## Where the pauses occurred

[Receiver metrics](ram-090-receiver.csv) and [individual gaps over 100 ms](ram-090-events.csv) separate three different measurements. An **arrival** gap is a silence between Linux receive timestamps on authenticated UDP fragments. A **socket** wait runs from that timestamp to the relay read. A **body** gap is between TCP picture completions in the relay, including late rejections. TCP has no per-packet arrival probe here. Comparing the two gap counts directly would mix different stages.

* **Desktop receiver.** Across 239,598 authenticated UDP fragments the longest wait to be read was 1.671 ms. The [previous 90-second tests](extended-wifi.md) saw a 724 ms wait with disk recording and a sub-millisecond maximum on one RAM control. The extreme reader stall did not recur across these eight RAM-backed UDP runs. There was no concurrent disk control, so storage alone cannot be credited. System-wide swap and memory pressure were still present.
* **Fold7.** Across four UDP runs the desktop saw 383 arrival gaps over 100 ms. In 323, the corresponding write completions on the phone were at most 75 ms apart. This comparison uses picture numbers and differences on each clock separately. After 336 gaps, fragments from at least two picture numbers arrived in the next 10 ms. Three or more arrived after 231 gaps. The phone finished writes during many of these silences, and then the desktop saw several pictures together. This places much of the variability between application writes and kernel reception. UDP elicited 846 refresh replies on Fold7 versus four on REDMAGIC. A skipped pending picture can trigger a refresh even if all packets arrived.
* **REDMAGIC.** UDP had five arrival gaps over 100 ms. TCP had 11 body gaps of at least 400 ms. During all 11 the desktop's ping to the phone peaked at 263–631 ms while its router ping stayed at or below 4.33 ms. During six, the phone's own router ping peaked at 276–603 ms. During the two longest Vodka gaps (701 and 645 ms), the game kept submitting the texture at intervals of at most 35 ms. These episodes implicate the phone's network path. The [TCP sender](../android/src/com/gta6/ifruit/ShareWire.java) waits for a previous reply after writing the next picture. A delayed reply can therefore also stall further production. The traces cannot identify which link or direction delayed a specific reply.

Desktop-to-router p95 was 50–71 ms during Fold7 runs and 3–19 ms during REDMAGIC runs. The shared wireless environment and control traffic differed between phones. Evidence for a single defective radio, access point, driver, codec or scheduler is insufficient. A useful follow-up is to repeat Fold7 with USB-only instrumentation, keeping video on Wi-Fi, and then move just the desktop to Ethernet for a separate control.

## Recording and controls

- Physical phones shared the same [moving Parkrun camera replay](camera-latency.md), played at 25 fps with a monotonic timestamp. Both used the hardware H.264 encoder. These are observations of the in-game Android tile at 1920 × 1080. Live sensor, touch and physical display scanout delays are outside this measurement. No battery or idle control was taken.
- The desktop and both phones used Wi-Fi on 6935 MHz at the connection checks. We checked each phone's wireless route, its peer connection and empty ADB forwarding and reverse lists. REDMAGIC used USB ADB and Fold7 used wireless ADB for setup and telemetry. Game video went over the LAN. Each round ran REDMAGIC followed by Fold7. PengVIn used UDP/TCP/TCP/UDP for REDMAGIC and the opposite order for Fold7. Vodka inverted both sequences.
- A first Vodka launch lost the GPU context before measurement. The restarted game verified the private texture and enabled direct D3D12 presentation. The timed runs recorded 33,034 submissions. In 7,757 the revision advanced between command recording and submission. The probe measures an opportunity to display a newer picture, excluding GPU execution and scanout.
- The [recorder](../scripts/benchmark/) put cropped RGB clock strips, capture timing, frame-time samples, phone logs, pings, socket counters, relay traces and Vodka presentation logs on private tmpfs. A 570 × 130 band uses 222,300 bytes per sample. Each completed strip was decoded and removed before the next one accumulated. Linux can swap tmpfs pages. Game assets and normal OS activity were outside the recorder. The pressure probe began partway through the second PengVIn run. Blank values mean unavailable.
- The reader matched 55,191 of 57,775 desktop samples to exact encoder input timestamps, with a minimum contrast margin of 25 and no upper age cutoff. Coverage was 81.59–85.54% on Fold7 with PengVIn, 99.40–99.75% on REDMAGIC with PengVIn, and 100% on Vodka. Missed samples can bias the age distribution. The reader uses the midpoint of each capture and the shortest round trip of six phone clock probes (20–42 ms). Clock asymmetry and capture cadence limit the precision of small differences.
- Host pings sampled the phone and router every 200 ms. The phone probed the router every 500 ms. The analysis aligns phone wall time to its elapsed clock via the median log timestamp offset. A peak includes any probe whose estimated round trip intersects a gap. Empty peaks have no overlapping reply. Write completion means the application handed off a picture. Actual transmission, retries and buffering below the socket are unobserved. A kernel receive timestamp can follow driver buffering. Host Wi-Fi counters cover all host traffic.
