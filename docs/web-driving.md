# Browser dashboard checks · 1.0.0 preview

For setup, see [Browser standby](driving.md#browser-standby). The dashboard uses the same game readings as Android. Speed comes from the vehicle if available. **Est.** marks a fallback calculated by the host. **Direct to pin** points straight to the waypoint until usable road guidance arrives.

## In-game checks on December 28, 2026

We used headless Chromium on the Linux PC with a fresh browser profile for each test. The browser redeemed each packaged game's own one-time browser link. It connected to the PC's LAN address. We sampled the game status and compared it with the browser's accessible button name and screenshots. The comparisons below are snapshots. During acceleration the status read and screenshot can capture different frames.

| Check | PengVIn 0.3.3 on Linux | Stock Vodka 0.9.0-rc.2 with VISE 0.9.8 under Proton |
| --- | --- | --- |
| Stopped without a waypoint | 0 km/h, Set a waypoint | 0 km/h, Set a waypoint |
| Parked with a game route, 360 × 820 | Left in 435.28 m, 1,295.57 m remaining. Displayed 435 m and 1.3 km. | Left in 435.38 m, 1,295.67 m remaining. Displayed 435 m and 1.3 km. |
| Switch units and resize to 860 × 770 | 0.27 mi and 0.81 mi, game phone stayed closed | 0.27 mi and 0.81 mi, game phone stayed closed |
| Driver exits | Vehicle reading and browser panel both cleared | Vehicle reading and browser panel both cleared |
| Driver re-enters | Direct to pin, 0.59 mi ahead | Direct to pin, 0.59 mi ahead |
| Accelerate | 5.98 m/s displayed as 13 mph. Left in 0.27 mi, 0.80 mi remaining. | 3.98 m/s displayed as 9 mph. Left in 0.27 mi, 0.80 mi remaining. |

![Narrow Chromium view of the left turn reported by Vodka](images/web-drive-vodka.png)

[Wide PengVIn view during acceleration](images/web-drive-pengvin.png)

The first PengVIn automation attempt waited for a continuous image stream to finish. Waiting for the page controls fixed the test. The first exit attempt landed in the pause menu. We returned to play and required game readiness before sending the exit key. Vodka's first map input left no active destination. We confirmed a highlighted route on the game map before repeating. The table shows the completed sequences.

The two isolated profiles used copies of the same truck save. We checked the running PengVIn relay against the package and confirmed that Vodka loaded the packaged ASI. Both profiles were restored and all 108 live save files matched their original hashes.

## Regression checks

- `node --test relay/test_web.cjs` exercises status updates with controlled time. It covers measured and estimated speed, route, direct bearing, arrival, invalid readings, socket loss, tab hiding, forgetting the pairing and the HTTP fallback. A failed WebSocket retry used to clear a fresh HTTP reading during development. Now only a socket that opened can clear it on disconnect.
- `python3 scripts/test-setup.py --expiry` uses the packaged Linux relay with a local game fixture. It deliberately declines WebSockets and supplies samples from [PengVIn](drive-26-pg.csv.gz) and [Vodka](drive-26-vod.csv.gz) over HTTP. It checks 320 × 704, 412 × 915, 852 × 756 and 740 × 320 CSS pixels, the wide centre gap, keyboard operation, stored units, disabling and re-enabling the panel, vehicle exit and unintended wake requests.
- A timed reading expires after the host's remaining lifetime, capped at 3.5 seconds. HTTP subtracts the request duration. WebSocket delivery subtracts observable browser event delay. That cannot measure all network queueing. Changing units never extends the deadline. Untimed older readings require a ready game.

## Package identities and limits

The two local package runs in UTC and Pacific/Honolulu produced identical checksums for nine artifacts. The Android APK stayed at build 51. The tested SHA-256 values were

| Package | SHA-256 |
| --- | --- |
| PengVIn Linux archive | `7e1f1805565178768da4eb1b42679c6656f96349ba4124ebc6f5b5fb17e47378` |
| Managed Linux relay | `d580c55a6c52f62dce98e22424c3f7d7768e6df12616515825ed740315b34cca` |
| Vodka VISE archive | `2172296992ea2bc3573256d164e744c72739b258c751bc148af5bd9ddff50450` |

The checksums and coverage above describe the original dashboard test. See [browser video recovery](browser-video.md) for subsequent builds and Firefox and WebKit checks. We checked one completed live sequence per runner. The browser sizes simulate narrow and wide displays. Physical handsets, hinge transitions, mobile browser sleep, screen-reader announcements, Safari, Firefox, Bogdy and a Windows desktop were outside the original route test. The [Android app checks](drive-fold.md) cover a different client.
