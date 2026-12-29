# Returning from Camera on Vodka and PengVIn

**Vodka now identifies the portrait that follows Camera.** Previously the first untagged picture could tell the client only that the camera stream had ended. The stock Vodka VISE plugin now carries a screen ID through GPU readback, compression and publication. This lets a compatible phone wait for the picture that belongs to the current controls.

The plugin changes IDs on phone visibility changes, Camera transitions and the first capture of a VISE canvas. The first new picture can have identical pixels to the previous one. The encoder allows that refresh and rejects old readbacks. The relay checks the ID again when it publishes. It retires gestures and queued buttons on a transition while preserving the request to stow. The [client protocol](../pengvin/ifruit-companion/README.md#third-party-phone-apps) describes how to send the ID on commands. Older clients that omit it have less protection. The standalone Windows source kit keeps its previous capture behavior.

A screen ID identifies a capture path during one activation. It cannot distinguish every menu drawn on the same surface. An ID match alone cannot establish that an animation has finished or a particular icon is visible.

The [follow-up on Vodka](vodka-control.md) traces the delay to the game and reduces the wait after a confirmed Camera exit. The figures below are the earlier baseline.

## Fold7 over router Wi-Fi

The [baseline](control-response.md) explains the Android timing points. Each row below contains 20 taps, two consecutive sets of ten. All delays are milliseconds from Android touch down. The draw column ends with the app issuing the bitmap draw and the commit column with Android's callback. Contact sensing and panel scanout are outside this test.

| Game and action | Status median | Decoded median | Draw median / p95 | Commit median / p95 | Draw medians by set |
| --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn open | 250 | 303.5 | 309.5 / 351 | 319.5 / 356 | 315 and 308.5 |
| PengVIn exit | 132.5 | 153.5 | 158.5 / 192 | 160.5 / 194 | 165 and 152.5 |
| Vodka open | 242 | 311.5 | 317 / 351 | 327.5 / 358 | 315 and 320 |
| Vodka exit | 234 | 286.5 | 290.5 / 330 | 293 / 331 | 293 and 284.5 |

All 80 measured taps matched status, decoded picture, draw and commit on the new ID. On all 20 Vodka exits the matching portrait committed before a later hidden status with another ID. The observer received only 28 pictures in those 20 portrait intervals. Waiting for multiple identical frames as confirmation could miss a short return.

Median time from decoded image to draw was 6.5 and 6 ms on PengVIn and 5 and 3 ms on Vodka, for open and exit respectively. These are medians of individual differences. The earlier Vodka medians were 290.5 ms for opening and 248.5 ms for the first untagged picture after Exit. The new runs were slower at those endpoints. The exit criteria changed and the sessions were separate, so this cannot isolate the cost of the new checks. The demonstrated gain is knowing which activation produced the return.

See the [events](control-route-events.csv), [summary](control-route-summary.csv), [relative traces](control-route-traces.json) and [reproduction steps](../scripts/benchmark/README.md#matching-the-return-before-automatic-stow).

## Desktop reference

After removing the test preview, a client on the game PC issued ten Camera and Exit pairs per game over local WebSocket. It timed receipt of the complete first JPEG for the matching ID on a separate stream. A second local viewer independently timed the same route. Each median below starts just before command submission. This path uses the local web interface and leaves out the Android relay, radio, decode and draw.

| Game and action | Status (ms) | First JPEG (ms) | Independent viewer (ms) |
| --- | ---: | ---: | ---: |
| [PengVIn](control-host-pg.csv) open | 242.6 | 294.8 | 294.8 |
| PengVIn exit | 135.7 | 146.8 | 146.7 |
| [Vodka](control-host-vod.csv) open | 229.4 | 277.2 | 276.9 |
| Vodka exit | 214.8 | 252.1 | 252.0 |

The two local viewers' first receipt times differed by less than 1 ms on each of the 40 commands. The desktop still waited roughly a quarter of a second for Vodka's return. The next useful measurement is inside the game between input, the viewfinder state change, GPU readback and JPEG publication. These runs cannot separate those stages or estimate radio delay by subtraction. The desktop used another client, input cadence and transport after the handset run.

## Test conditions and limits

- December 29, 2026. One isolated session per game, on foot, PengVIn 0.3.3 on Linux first and stock Vodka 0.9.0-rc.2 with VISE under Proton Experimental second. The loaded plugin SHA-256 prefixes were `99203b680829f1bf` and `8ffe715fcbca7b61`. The games started their packaged relays. A local viewer remained connected, logging numeric markers in RAM. It saw 1,009 timed Camera pictures on the measured PengVIn routes and 1,661 on Vodka. These counts belong to that viewer.
- The same instrumented build 51 preview as the baseline (`08c7208d54a752bc`) ran on the Fold7 cover screen at 1080 × 2520 with Android 17. We used encrypted Android pairing and checked router Wi-Fi and TCP peers. Wireless ADB supplied taps and timestamps. Forward and reverse lists were empty. The release APK did not include the probe.
- Each game had one pilot pair per client. During each Android pilot, a zero-motion look request succeeded on the current Camera ID and returned HTTP 409 on the previous ID. A combined readiness check failed during Vodka wake before the first measured tap. We rechecked readiness before continuing. The final 40 down events per game and associated status, stage, draw, commit and recorded stow events matched the relative traces.
- The test covered Camera entry and exit. It did not exercise a fresh motion replay, recording, gallery, VISE overlays, Android screen sharing, last-viewer reconnection, native Windows or a second physical phone. REDMAGIC was locked. See [both phones' earlier motion replay](camera-pan.md) for the separate stabilization test.
- We removed the preview after each run, compared installed package paths and movie lists, restored the isolated plugins and profiles and verified all 108 original save hashes. The model service was paused for gameplay and passed its health check after warming up again. Both packaging passes produced the same nine checksums. The signed Android APK matched the prior local package.
