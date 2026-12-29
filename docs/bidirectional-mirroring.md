# Android and the in-game handset

The baseline comparison uses iFruit Companion v0.8.0, Vice-Versa commit [3d2d55b](https://github.com/elmariolo/vice-versa/tree/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138) and FruitBridge commit [4564e27](https://github.com/f-taj/FruitBridge/tree/4564e277fa6fdce81829040b83947ecef35fdd32). The Android changes here are opt-in. They require no new Android permissions and work with the existing authenticated status protocol. They do not share the Android display.

## How Vice-Versa handles the two directions

| Path | What travels over the link | Who controls it |
| --- | --- | --- |
| Game to Android | The Windows DLL reads the game menu before painting Android over it. Its [private protocol](https://github.com/elmariolo/vice-versa/blob/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138/source/dll/src/menu_protocol.h) sends 512×1024 JPEGs, game alerts and caller assets through an ADB reverse tunnel. | [Gestures](https://github.com/elmariolo/vice-versa/blob/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138/source/android/app/src/main/java/com/viceversa/app/MenuView.java#L72-L109) and volume keys become directional, accept and back buttons. Our positional touch, scoped input and camera controls should stay in place. |
| Android to game | [The ADB helper](https://github.com/elmariolo/vice-versa/blob/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138/source/dll/src/link_service.cpp#L582-L625) starts scrcpy 5.1. It receives H.264, decodes it on the PC and keeps a recent RGBA frame for the phone texture. | A separate [control channel](https://github.com/elmariolo/vice-versa/blob/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138/source/dll/src/link_service.cpp#L479-L521) returns pointer and key events. An Android screen capture permission alone provides no such channel. |

The useful distinction in the [switch logic](https://github.com/elmariolo/vice-versa/blob/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138/source/dll/src/phone_switch.h#L26-L41) is that displaying an image and granting input are independent. The [render order](https://github.com/elmariolo/vice-versa/blob/3d2d55bed22a5e07bd5eb7a9590f4ee38c927138/source/dll/src/d3d12_hooks.cpp#L328-L360) keeps the Android picture out of the next game-menu capture.

## v0.9.0 implementation

[Pair and share](../android/README.md#share-android-with-the-in-game-phone) using the Android tile. The two directions take turns. The game streams MJPEG to Android and accepts scoped input. Opening Android in-game blocks new forward frames, clears cached pixels and rejects remote actions. Use the physical game controls to generate a pairing code or leave the tile. The optional **Follow the in-game phone** setting wakes a foreground standby viewer on a fresh open. **Use volume buttons to take photos** sends one camera action per press.

- **Pairing.** The native relay opens HTTPS on the chosen private address at TCP 9768 by default in managed games. Moving the [web page](guide.md#if-the-browser-or-apk-download-page-will-not-open) leaves this port alone. Select requests a 60-second, single-use QR. The Android app verifies the displayed origin, certificate fingerprint, validity and IP address before exchanging the ticket. The relay derives a separate bearer for Android. The legacy browser ticket cannot start an upload. A certificate change requires pairing again. Unpair rotates game credentials for all clients.
- **Android.** [MediaProjection](https://developer.android.com/media/grow/media-projection) asks for permission on each start. A visible foreground service captures the latest image, fits it into a portrait frame, checks for changes, and starts with quality-75 JPEG over a persistent TLS connection. JPEG and heartbeats wait for a reply. On TCP the app can have up to two ordered AVC requests outstanding. Auto tries encrypted UDP during motion and moves AVC to TLS over TCP on sustained delivery trouble. Static content drops from a 33 ms check interval to 80 ms and then 160 ms. An empty heartbeat maintains the three-second lease. The existing optional lock-screen handset service uses WebSocket events without a video viewer. Screen sharing stops on lock.
- **Both ports.** The relay bounds JPEGs to 512 KiB and 512×1024, then decodes them away from the game thread. Both plugins use a per-session software OpenH264 decoder on a worker for AVC. Decoded images must be 512×1024. The private game endpoint accepts a single session while the tile is open. Android remains the input device. The native forward paths reduce capture to roughly 20 Hz after 1.2 seconds of stillness, subject to the configured cap. Motion, input and camera transitions resume normal pacing.
- **PengVIn.** The [native app](../pengvin/ifruit-companion/src/android_tile.rs) owns the screen through PhoneApi. The optional renderer helper is unnecessary for this tile.
- **Stock Vodka.** The [VISE app](../vodka/asi/android_tile.hpp) uses direct D3D12 updates on its verified 512×1056 target with a VISE sprite fallback and rebinds the original on exit. [FruitBridge](https://github.com/f-taj/FruitBridge/blob/4564e277fa6fdce81829040b83947ecef35fdd32/windows/scripts/fruitbridge.luau#L1314-L1345) informed this approach. The game can keep reporting the original target ID even while showing the private picture. We verified this in-game. VISE overlay ownership and handset identity also govern restoration.

### Motion and fallback

A successful authenticated start advertises `X-iFruit-AVC: 1` only through a compatible plugin and relay. Without it the app keeps sending independent JPEG frames. The reverse stream uses one POST per frame, the project's equivalent of MJPEG. The game-to-phone stream still uses multipart MJPEG.

See the [presentation and recovery study](flight-video.md) and the earlier [capture, Wi-Fi and GPU pacing measurements](pace-video.md).

After two pictures without feedback the sender can request an independent picture at 80 ms. A single outstanding picture keeps the 120 ms threshold. A fresh authenticated 205 for a picture sent after that request can trigger one retry after 30 ms. Older replies cannot trigger the early retry. Otherwise the first retry waits 90 ms and later retries wait 180 ms. Acceptance resets the recovery state. Persistent failure still switches to the reliable connection.

With the switch enabled, six changed captures at intervals of at most 120 ms start an Android hardware MediaCodec encoder. On compatible devices, MediaProjection feeds a SurfaceTexture. OpenGL ES scales and letterboxes the latest frame, compares fitted pixels on the GPU and draws changed frames into the encoder surface. JPEG stills use a readback. The ImageReader and bitmap path remains available when GPU capture is unavailable. The app requests baseline AVC with [adaptive bitrate and keyframe sizing](rate-video.md) starting at 1.8 Mbit/s with no B-frames and attaches codec headers to keyframes. The phone sends Annex B access units up to 512 KiB via `/api/share/avc` on TCP or [encrypted UDP](datagram-video.md) on the same port number. Both feed the same game decoder. With a timestamped sender, the relay discards AVC pictures over 100 ms behind the fastest relative transit and requests a new IDR. It suppresses dependent pictures until a fresh IDR arrives.

Unsupported hardware, encoder failures or a 422 decoder rejection select JPEG for the rest of the session. Loss of authentication, a closed tile or a broken connection ends sharing. After 400 ms of stillness the app releases the encoder and sends the latest image as JPEG. This also resets decoder history. Only heartbeats follow until the next change.

## Direct Wi-Fi tests

See [capture scheduling, Vodka uploads and Wi-Fi recovery](steady-video.md), [direct capture and GPU scaling](gpu-video.md), [dependency-aware H.264 recovery](recovery-video.md) and [adaptive transport and Vodka presentation](adaptive-video.md) for current settings and measurements. The [repeated RAM-backed comparisons](ram-wifi.md) cover two minutes per run on each phone, port and transport. The [extended Wi-Fi tests](extended-wifi.md) measure the revised receiver, recovery and Vodka submission timing. The [encrypted datagram comparison](datagram-video.md) covers both transports, including UDP loss and TCP fallback. The [direct presentation results](direct-presentation.md) cover stale-frame recovery and the private D3D12 target. The [transport and presentation benchmark](transport-latency.md) compares the bounded upload window, decoder buffer reuse and Vodka presentation changes against the surface encoder baseline. The [moving camera benchmark](camera-latency.md) compares encoder-to-display time on the original and optimized Android paths. The grid measurements below used the original byte-buffer encoder.

The Android tile received the moving [test grid](../android/tests/share-grid/GridActivity.java) on both ports. The same preview APK ran each mode with **Use hardware H.264 for motion** on or off. Both handsets logged `c2.qti.avc.encoder`. JPEG denotes the independent-frame fallback at quality 75. H.264 denotes a session with motion switching enabled. [Per-run measurements](streaming-090-wifi.csv) include all four resume times and both charge readings.

| Game | Handset | Mode | Received Mbit/s | Frame age median / p95, ms | Resume command median, ms | Desktop median, ms |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | JPEG | 7.069 | 147.8 / 201.1 | 191 | 13.4 |
| PengVIn | Fold7 | H.264 | 1.477 | 131.9 / 162.6 | 174.5 | 13.7 |
| PengVIn | REDMAGIC | JPEG | 6.905 | 137.8 / 174.9 | 246 | 13.9 |
| PengVIn | REDMAGIC | H.264 | 0.392 | 171.6 / 210.2 | 222.5 | 13.6 |
| Vodka | Fold7 | JPEG | 6.613 | 169.4 / 264.4 | 218.5 | 32.85 |
| Vodka | Fold7 | H.264 | 1.493 | 197.5 / 230.9 | 231 | 29.1 |
| Vodka | REDMAGIC | JPEG | 6.31 | 191.2 / 242.9 | 261.5 | 29.4 |
| Vodka | REDMAGIC | H.264 | 0.542 | 240.6 / 1237.5 | 325 | 30.7 |
| Vodka | REDMAGIC | H.264 repeat | 0.404 | 230.2 / 271.9 | 290.5 | 32.9 |

**What the numbers cover**

- Each 15-second motion window used a separate private 1920×1080 Sway session per game on Linux. Vodka ran under Proton with VISE. Both used the native relay as a separate process. The phones routed to the PC through wlan0 and the PC used wlo1. The pinned TLS listener on TCP 53317 saw the handset LAN peers. There were no ADB forward or reverse mappings. ADB handled test setup, clock probes and tap commands. Fold7 used wireless debugging and REDMAGIC NX769J used USB debugging.
- Traffic uses the change in received TCP bytes on the handset socket, including TLS overhead. Frame age uses the difference between the visible grid timestamp and desktop capture midpoint, aligned with the shortest of three Android uptime probes. The best probe round trips were 25–41 ms. Clock asymmetry, 10 ms uptime granularity, capture duration and rejection of low-contrast stamps limit precision. This measures the image at the compositor.
- Four commands resumed a paused grid after each run. Timing starts at command dispatch and ends when the desktop marker moves over 27 pixels. It includes input automation and screen capture. The still timeout had elapsed, so these measure resuming through JPEG, including in adaptive mode. They cannot establish physical touch-to-photon latency or isolate AVC latency.
- Desktop times come from the PengVIn overlay and Vodka window title. Capture itself costs time. The PengVIn idle sample overlapped an APK build and is excluded. Vodka's idle tile medians were 32.7 and 33.5 ms. Scene and load variations limit any estimate of codec overhead. The charge counters and external power on the Fold7 preclude a battery comparison.

**Interpretation.** With the synthetic grid, H.264 saved 77–79% of received bytes on Fold7 and 91–94% on REDMAGIC. REDMAGIC displayed older median frames in both games. Fold7's direction varied by game. Use the switch to compare JPEG when input response matters. The grid is highly compressible. These samples do not predict the same savings for a camera or establish a visual-quality match.

The first Vodka REDMAGIC AVC window included a gap in received bytes. The displayed timestamp repeated and maximum age reached 1,795 ms. An independent repeat had a 272 ms p95. Both runs are included. The cause of the gap is unresolved. A separate Vodka launch exited with an AMD GPU page fault before any Android upload. The subsequent launch ran all Vodka measurements.

**Automatic fallback check.** After timing finished, a lab-only relay replaced the first AVC payload with invalid data on the REDMAGIC to Vodka path. The game returned 422. Android logged the switch to JPEG. The same TLS connection carried 332 successful frame requests before Stop and the moving grid stayed visible. The fault injection is absent from the distributed binaries.

## Earlier measurements from December 27, 2026

### Live Android-to-game tests

Each 20-second trial used a moving [test grid](../android/tests/share-grid/GridActivity.java) with a binary Android elapsed-time stamp. Both games ran in private 1920×1080 headless Sway sessions on Linux, with stock Vodka and VISE 0.9.8 under Proton. A separate app package preserved existing pairings. The native relay ran as a separate process on isolated ports. The Fold7 used wireless ADB and the REDMAGIC NX769J used USB ADB, both with reverse port forwarding. ADB was part of the test setup only. These results do not predict direct Wi-Fi performance or isolate differences between phones.

| Port | Handset | Tap command to visible motion, median | Frame age, median / p95 | Received | Desktop frame time, median |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 204 ms | 161 / 268 ms | 4.88 Mbit/s | 15.4 ms |
| PengVIn | REDMAGIC | 255 ms | 163 / 187 ms | 8.15 Mbit/s | 16.2 ms |
| Vodka | Fold7 | 253 ms | 255 / 357 ms | 5.03 Mbit/s | 33.8 ms |
| Vodka | REDMAGIC | 244 ms | 169 / 198 ms | 8.06 Mbit/s | 27.8 ms |

Each tap result is the median of four unpause commands, timed from launching Android's input command until the moving marker shifted over 27 pixels on the desktop. It includes ADB dispatch and desktop capture. Physical touch-to-photon latency requires separate instrumentation. The [sample summary](streaming-090.csv) includes clock uncertainty and capture times. The best clock probes took 38–53 ms round trip. Frame ages use the midpoint of desktop captures and the lowest round-trip clock estimate. No accepted grid stamp went backward.

PengVIn’s idle tile measured 15.3 ms per desktop frame. Vodka’s idle median changed from 23.8 ms before to 33.6 ms after the trials. That drift prevents a reliable overhead estimate. Traffic includes TLS overhead on the receiving socket. Pausing the grid reduced traffic to about 0.003 Mbit/s in the short stationary checks. Neither result establishes a battery saving.

### Codec and browser experiments

The standalone grid app drew a 512×1024 test pattern, 300 frames at 30 fps. The JPEG path compresses at quality 75 and decodes locally. The AVC path converts to YUV and submits to hardware `c2.qti.avc.encoder` at a 1.8 Mbit/s target. It ends at encoded output. Neither includes game rendering, transport or MediaProjection.

| Device | Path | Output rate | Draw to output, p50 / p95 | Mean net current |
| --- | --- | ---: | ---: | ---: |
| Fold7 | JPEG with decode | 9.07 Mbit/s | 12.7 / 17.6 ms | −6.4 mA |
| Fold7 | Hardware AVC | 1.29 Mbit/s | 27.4 / 31.5 ms | −0.8 mA |
| REDMAGIC | JPEG with decode | 9.10 Mbit/s | 15.4 / 24.8 ms | −142.8 mA |
| REDMAGIC | Hardware AVC | 0.51 Mbit/s | 53.4 / 62.5 ms | −179.7 mA |

[BatteryManager](https://developer.android.com/reference/android/os/BatteryManager) supplied 40–41 whole-device current samples per trial at 250 ms intervals. Charge counters did not move within the short runs. Fold7 was on external power. REDMAGIC reported discharging. The readings cannot rank energy consumption. A useful comparison needs long unplugged trials at matched brightness, content, link, temperature and quality, with a decoder on both paths.

The optional [WebRTC loopback test](../android/tests/share-grid/assets/trial.html) connects two peers in a WebView on the same phone. Fold7 used VP8 at 578 kbit/s and 28.5 fps. Among 284 samples the canvas-to-video median was 40 ms and p95 was 55 ms. REDMAGIC gathered two host candidates but never connected. This leaves browser-to-desktop delivery unverified.

### Running the grid

Use a dedicated test device. Build a separate APK into a fresh directory. The default grid needs no permissions. Its moving marker toggles pause when tapped. Only the optional loopback build requests Internet permission for local ICE sockets. It exchanges candidates in memory and has no external signaling service.

```sh
bash android/tests/share-grid/build.sh /tmp/ifruit-plain
adb install /tmp/ifruit-plain/ShareGrid.apk
adb shell am start -S -n com.gta6.ifruit.testgrid/.GridActivity
# Start sharing with the single-app picker and choose iFruit test grid.
# End sharing before the separate codec trials.
adb shell am start -S -n com.gta6.ifruit.testgrid/.GridActivity --ez jpeg true
# Wait for the 300-frame report before starting each subsequent trial.
adb logcat -d -s iFruitGrid:I
adb shell am start -S -n com.gta6.ifruit.testgrid/.GridActivity --ez codec true
# Optional WebRTC trial, signed with the same test-only key
GRID_TEST_KEY=/tmp/ifruit-plain/test.p12 bash android/tests/share-grid/build.sh /tmp/ifruit-web --loopback
adb install -r /tmp/ifruit-web/ShareGridLoopback.apk
adb shell am start -S -n com.gta6.ifruit.testgrid/.GridActivity --ez web true
```

For live frame age, run `python3 android/tests/share-grid/measure.py --live TRANSPORT_ID` while the test grid is moving. Add `--vodka` for VISE. Use the numeric transport ID from `adb devices -l`. The tool needs NumPy, Pillow, grim and a dedicated 1920×1080 Wayland output at 1× scale, with the game filling the screen in the same in-car phone view. It samples a 570×240 region at (1020, 290) in memory. Check placement before interpreting results. For offline replay, supply `--replay DIRECTORY` with numbered PPM crops and a `time` file. Lines are `clock desktop_start_ms desktop_end_ms device_uptime_ms` and `frame number desktop_start_ms desktop_end_ms`.

The four in-game tests used a separately named Android test package and desktop builds from this branch. Later packaging included a competing-overlay guard on Vodka and immediate QR removal after redemption. A separate package check used synthetic HTTPS frames, verified session isolation and checked restoration. Neither incoming calls during a share nor native Windows execution was covered.
