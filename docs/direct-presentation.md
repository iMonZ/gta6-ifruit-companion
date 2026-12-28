# Direct presentation and stale-frame recovery in 0.9.0

The clearest change was on Vodka. From encoder output to first desktop observation, median latency fell by 37.8 ms on REDMAGIC and 25.8 ms on Fold7. Long network gaps still matter. The REDMAGIC picture reached 868.5 ms of age on Vodka despite frame dropping.

## In-game measurements

Each arrow compares the earlier 30-second run at `7bab0ff` with the new 30-second run. These were sequential measurements on the same hardware, with different game and network load. Times are in milliseconds. Discards include both late and dependent AVC pictures. See the [CSV](direct-090-wifi.csv) for all stages, network probes and sample counts.

| Port | Phone | Output to visible p50 | Output to visible p95 | Age p50 | Age p95 | Desktop p50 | Mbit/s | Discards / received |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 56.5 → 61.3 | 83.1 → 86.9 | 129.6 → 136.9 | 161.1 → 174.5 | 15.2 → 15.0 | 2.13 → 2.098 | 2 / 742 |
| PengVIn | REDMAGIC | 70.6 → 64.4 | 106.2 → 91.5 | 163.2 → 152.7 | 199.9 → 199.3 | 15.8 → 15.0 | 2.165 → 2.136 | 0 / 724 |
| Vodka | Fold7 | 119.1 → 93.3 | 161.2 → 129.2 | 193.1 → 186.7 | 257.3 → 238.8 | 33.7 → 34.4 | 2.061 → 2.07 | 4 / 719 |
| Vodka | REDMAGIC | 124.3 → 86.5 | 170.8 → 120.1 | 206.9 → 165.3 | 276.2 → 237.3 | 34.3 → 34.55 | 2.139 → 2.157 | 2 / 704 |

## What the renderer does

The Vodka script allocates a private 512 × 1056 render target, separate from the native phone and VISE readback sizes. It still owns attachment, input, lifetime, focus and call checks. Before any direct write, a fenced GPU readback verifies a row of the setup artwork against the expected outline, arrow and background. The plugin tags that resource with the current tile generation. The normal VISE sprite path remains available if verification fails.

Once verified, the script queues a neutral backing sprite. When the renderer finishes drawing the target, the D3D12 hook takes the newest published picture, updates a free upload buffer when its revision changes, and records the texture copy before the game transitions the target for sampling. It restores the resource state and leaves the game's transition in place. Four slots use queue fences to prevent CPU writes while a copy is in flight. Busy slots are skipped. A 250 ms lapse in updates returns control to VISE. There is still one backing draw and a GPU copy per active pass, including during stillness.

During the benchmark the log reported a verified private texture, direct D3D12 presentation and a normal Back close. No fallback timeout occurred. On an earlier launch the AMD graphics context was lost before the tile opened. A subsequent trial kept the VISE fallback because an initial marker was missed. Neither trial contributed timing samples. The final identification test uses the unmodified embedded setup image.

## What the transport drops

The pinned TLS connection still has a two-request window. The phone marks each AVC access unit with monotonic time at capture. After the full body arrives the relay compares elapsed handset and relay time against the fastest relative transit seen since start. Over 100 ms of excess delay triggers a discard before forwarding to the game. The relay requests an IDR through the ordered reply, drops dependent pictures and resumes on a timely IDR. If recovery fails for 1.5 seconds of continued uploads it ends the stream. The existing game lease and Android timeouts still apply. Older senders without the start timestamp retain the previous behavior.

This avoids showing delayed frames and wasting game decode work. It does not recover bandwidth already spent or bypass TCP head-of-line blocking. An old picture can stay visible while the stream recovers.

A separate Vodka test held AVC unit 110 for 350 ms at the relay on REDMAGIC. Units 110 and 111 were discarded. Unit 112 was an IDR and reached the relay 103 ms after the last discard. It and subsequent pictures received 204. The injected stall was excluded from the performance table. During a separate 4.03-second pause all 84 desktop samples showed one timestamp and only 1,596 bytes arrived.

## Timing checks

The earlier [transport comparison](transport-latency.md) found a median 98.6 ms on REDMAGIC and 99.6 ms on Fold7 from game acceptance to a desktop observation in its two traced Vodka runs. With direct updates the corresponding medians were **71.8 ms** (429 matched frames) and **79.6 ms** (492). Relay body completion to game reply was about 4 ms on both. The breakdown uses unique size and timing matches, excluding ambiguous matches and pictures with additional codec headers. The aggregate table uses all matched timestamps.

On Vodka the original reader rejected many pictures under a changing perspective. We located the center of the stripe using the leading dark cells and fitted the cell positions for contrast within four pixels, independently of the timestamp value. We then matched readings against the encoder log. This retained 536/537 REDMAGIC samples and 644/644 Fold7 samples, with no backwards timestamps. Rechecking the prior Vodka captures with this method moved median age by less than 1 ms. The table preserves the previously reported baselines.

The game ran in an isolated 1920 × 1080 session. Stock Vodka used VISE under Proton. A test player replayed the same portrait crop of the Parkrun moving camera sequence at 25 fps on each physical phone. Android shared only that player. The preview builds logged the player's clock and hardware encoder timing. The lab relay logged times and sizes without recording screen contents. Before every main run we checked the wlan0 route to the PC, the actual TLS peer on port 53317 and empty ADB forward and reverse lists. ADB handled test control and clock probes.

Frame age includes repeated desktop samples. Post-encode time counts the first observation of each distinct matched picture. The latter can look good during a freeze if only fresh pictures get through. Clock alignment uses the shortest of three uptime probes and the capture midpoint. Small differences are within measurement uncertainty. The end point is the first desktop capture, excluding physical panel scanout. The game-reply interval includes render scheduling and capture overhead.

PengVIn had mixed results. REDMAGIC had no in-window drops, although two were recorded during warm-up. Its lower median cannot be attributed to discards in the measured window. Fold7 showed higher median and p95 frame age. Applying a second check that accepts lower contrast when the observed clock exactly matches an encoder input changed median age by under 1 ms across all four PengVIn observations, including baseline. Small changes in desktop frame time cannot isolate plugin cost without a synchronized idle control.
