# iFruit Companion release goals

These are acceptance criteria for future releases. The version in a test build does not mean that milestone has shipped.

| Milestone | What a player should be able to do | Evidence to collect before release |
| --- | --- | --- |
| **v0.9.0 · Streaming and connectivity** | Pair securely from the game, share a chosen Android app and stay connected as motion or Wi-Fi quality changes. | Exercise setup, invalid and expired pairing, revocation, privacy on lock, adaptive bitrate, refresh recovery and fallback. Measure frame age, touch-to-visible response, host frame time, bandwidth and handset energy separately. |
| **v0.10.0 · Second screen** | Follow a route and see driving information on the handset. Switch between Fold7 cover and inner screens without losing the route. | Compare guidance and telemetry with the game during rerouting, vehicle changes and reconnects. Check rotation, folding, safe areas, legibility and touch targets on both phones. |
| **v0.11.0 · Camera Pro** | Stabilize the camera, use physical controls and start, stop and review recordings. | Compare steady and moving footage, measure control response and verify playable files, interruption handling, storage exhaustion, permission denial and an unambiguous recording indicator. |
| **v1.0.0 · Compatibility and polish** | Install, upgrade, play and uninstall across supported runners without losing settings or saves. | Qualify additional runners. Publish a feature matrix with exact tested versions and explicit gaps. Test clean installation, upgrades, rollback, conflicts, repeated sessions and long runs with the packaged builds. |

For every milestone, check the signed or packaged artifacts separately from instrumented previews. Record the test environment, sample counts, failures, uncertainty and known limitations. Keep reproducible regression tests and accessible instructions for setup, recovery and removal. Preserve existing installations and saves during qualification. Release publication is a separate decision.

The [streaming studies](bidirectional-mirroring.md) track the current measurements. The [Android stream report](stream-report.md) explains the on-device measurements and their limits.

The [driving dashboard preview](driving.md) covers minimap turns, direct waypoint fallback and vehicle speed. Build 22 passed simulated posture and window changes on Android 16. The Fold7 cover and REDMAGIC passed a Wi-Fi replay and restart. [Build 26](driving.md#live-driving-checks--build-26) kept guidance visible during a loss of phone controls and passed interruption and exit checks on both runners. Speed comparisons cover 83 moving intervals. Physical folding, independent speed calibration, switching vehicles and longer route comparisons remain open.

The [Camera Pro preview](camera-pro.md) records the game viewfinder and supports local replay. The new queue passed a controlled replay. Per-viewer pacing reduced stalls in a controlled Wi-Fi replay. A [live comparison](camera-pacing.md) found no consistent benefit from more aggressive backoff or spaced writes. A [live TCP comparison on both runners](camera-tcp.md) found lower average pause time with CUBIC but a worse maximum pause on Vodka. Both phones still showed long pauses. [Low-space recovery](camera-pro.md#storage-recovery--build-24) passed in an Android 16 emulator. [Interrupted recording recovery](camera-pro.md#interrupted-recordings--build-25) passed a forced stop and restart on Android 16 and [both handset previews](camera-pro.md#physical-recovery-and-three-minute-replay). The signed emulator build also recovered from a blocked output folder. Live cadence, physical stabilization and media permission denial remain open.

The [runner matrix](compatibility.md) covers checked upgrades and rollback, the experimental Bogdy profile, and VIvidia's graphics timeout. Additional hosts and parity testing remain open.
