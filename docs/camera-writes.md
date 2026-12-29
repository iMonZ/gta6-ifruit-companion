# When Vodka's video stream waits on the socket

[Earlier investigation](camera-timeline.md#vodka-and-delivery) · [In-game measurements](camera-writes.json.gz) · [Fixed replay](camera-framing.json.gz) · [Verification](../scripts/benchmark/README.md#camera-socket-writes)

**Keep chunked delivery as the default.** The alternative eliminated the observed 24-byte stalls, but the longest Fold7 pause grew in both comparisons. To try it with a paired Android viewer, set `IFRUIT_CAMERA_CHUNKED=0` on the game process for the embedded relay or on the separate native relay. Restart that process and reconnect. Unset the variable and restart to switch back.

## What the new trace shows

In four live Vodka recordings on December 29, 2026, **all three saved-video pauses above 250 ms overlapped slow desktop socket writes**. The game continued producing pictures. Across all four recording windows, the longest interval between completed pictures entering the phone's relay subscription was 53.85 ms. A stalled write prevents the relay from selecting another picture for that viewer, while its reader continues to receive new ones. The relay can replace queued pictures or skip them for pacing. The phone preserves the game timestamps in the movie, so two pictures arriving close together can still leave a large gap in the file.

The chunked Fold7 take paused for 271 ms at 35.64 seconds. There were 309.19 ms between the relay's selections of the two recorded pictures. Two socket writes occupied 308.88 ms of that interval. The first took 80.52 ms for 8,026 bytes and the second took 228.37 ms for just 24 bytes. A short write can wait behind data already queued. These timings locate the wait at the sender. They cannot separate TCP retransmission, radio scheduling, receiver buffering and phone-side delays.

### Changing HTTP framing

The Android viewfinder already asks for one dedicated HTTP/1.1 connection and a multipart stream. Each JPEG has its own length. With HTTP chunked encoding, Go can flush a separate two-byte delimiter after a large picture. A 24-byte encrypted write is consistent with that behavior. The trace records sizes and times only, so its contents are unknown.

The alternative lets the connection close mark the end of the HTTP body. The relay passes an internal identity setting to Go. The packaged wire test checks that the viewer sees neither a Transfer-Encoding header nor an overall Content-Length. The individual picture lengths remain intact. This applies only to authenticated Android requests for timed multipart video on a dedicated HTTPS connection with unknown body length. Browser requests, shared connections, control and Android screen sharing keep their existing framing.

### Live game results

| Phone | Framing | Frames | Changed pairs | Writes ≥32 ms | Of those, 24 bytes | Selection gaps >100 ms | Video gaps >250 ms | Longest video interval |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Chunked | 1,397 | 133 | 64 | 39 | 24 | 1 | 271 ms |
| Fold7 | Close | 1,346 | 155 | 32 | 0 | 17 | 2 | 326 ms |
| REDMAGIC | Chunked | 1,556 | 205 | 10 | 5 | 3 | 0 | 188 ms |
| REDMAGIC | Close | 1,597 | 199 | 0 | 0 | 0 | 0 | 80 ms |

All 44 selection gaps over 100 ms overlapped at least one slow write. The two Fold7 pauses with the alternative framing occurred at 45.37 and 47.23 seconds. Writes of 10,189 and 13,232 bytes took 332 and 261 ms. Eliminating the tiny slow writes did not eliminate the pauses. The REDMAGIC results are encouraging but come from one take per mode.

We used two fresh 1080p stock Vodka VISE sessions under Proton with copied saves, frame generation off and the local model paused. Chunked ran first. We verified the loaded plugin against the packaged copies (SHA-256 prefixes `a1d3df97b395` and `b5f7851511e5`). Each session used Fold7 Standard then REDMAGIC Early. Each handset recorded a 60-second replay of its own filtered pan through the local game look API, followed by a double Exit. All four returned one Back and produced silent H.264 recordings. The pan commands originated on the desktop. No live gyro or phone camera was involved.

The build 53 recording preview used Wi-Fi through the router with no ADB forwarding. REDMAGIC used USB debugging and Fold7 wireless debugging, which can add traffic. We verified the handset hashes and decoded all 5,896 frames. The two modes ran at different times with varying traffic, scene details and picture sizes. This comparison cannot establish causality or qualify another runner.

### Controlled replay over Wi-Fi

To hold picture sizes and motion constant, the desktop looped 300 consecutive Vodka JPEGs at 44 Hz, averaging 22,862 bytes per picture. The same Linux relay binary served both modes. The preview recorded about 22 seconds per trial using the same router and pacing choices as in the game. Fold7 ran chunked, close, close, chunked. REDMAGIC ran close, chunked, chunked, close. All 3,921 phone receipt samples matched relay selections without recording queue overflow. All eight files passed hash and decode checks.

| Phone | Framing | Frames | Changed pairs | Video gaps >250 ms | Longest interval | Total excess time | Relative age p95 | Time above 250 ms relative age |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | Chunked | 842 | 250 | 11 | 477 ms | 1,227 ms | 465 ms | 17.4% |
| Fold7 | Close | 869 | 277 | 8 | 591 ms | 1,273 ms | 365 ms | 11.3% |
| REDMAGIC | Chunked | 930 | 290 | 0 | 74 ms | 0 ms | 66 ms | 0% |
| REDMAGIC | Close | 931 | 297 | 0 | 68 ms | 0 ms | 68 ms | 0% |

Counts and excess time sum both takes. A 300 ms video interval adds 50 ms to excess time. The last two columns average the two per-take measurements. Every 10 ms between the first and last phone receipts, we measured how old the newest available picture was at the recording queue, subtracting the shortest observed arrival-minus-source offset in that take. A picture ages as it waits for a replacement. This method hides constant delays and excludes startup. It cannot measure absolute latency, touch response or screen presentation.

The independent desktop viewer had a 323 ms arrival gap in the first Fold7 replay. It had its own replay origin, so we checked the phone's subscription directly. Subtracting `queued_us` from `at_us` gives the relay's completion time for each incoming picture, including ones it skipped. Within the publication range of each phone recording the largest interval was 23.35 ms across all eight trials. Every 44 Hz publication through each phone's last receipt had a relay decision. In Fold7 take three one publication was missing at the end of the trace, more than four seconds after the final recorded receipt. The independent viewer's gap does not explain the phone pauses.

### Decision and scope

Fold7 spent less time holding old pictures in the fixed replay with close-delimited delivery, yet its worst pause and total excess time increased. In the game it also recorded two long pauses instead of one. REDMAGIC had no socket writes of 32 ms or more in any fixed replay. The improvement in its single live comparison needs replication under load. Neither result warrants a default change.

The final candidate makes close-delimited delivery opt-in. The two in-game builds preceded that default selection. We verified both modes on the rebuilt packaged Linux relay with a delayed HTTPS reader, checked the unchanged build 53 APK and compared all nine artifact hashes across two builds. The final archive has no independent in-game retest here. These trials cover the game-to-phone viewfinder and saved recordings only. They do not measure Android tile upload, H.264 transport in the other direction, or PengVIn presentation.
