# Keeping H.264 ready when Wi-Fi video switches to TCP

**Keep encoder reuse for UDP to TCP recovery.** In a controlled interruption, the visible gap on REDMAGIC fell from 243 to 115 ms on PengVIn and from 294 to 142 ms on Vodka. The Fold7 differences were smaller than one game frame. Recovery still takes time, particularly on REDMAGIC.

[Trial measurements](fallback-45.csv) · [Relative timing traces](fallback-45.json.gz) · [Reproduction instructions](../scripts/benchmark/README.md#controlled-udp-fallback)

## What changed

When a nonblocking UDP write accepts zero bytes, the Android sender keeps the already encrypted packet and briefly waits. It checks that the buffer is still untouched. One picture shares up to three retry waits of 0.2, 0.4 and 0.8 ms. A measured wait budget of 2 ms stops further retries. Scheduling can delay wake-up beyond that budget. The sender never replays a partial write or retries an I/O exception. A successful retry keeps the existing UDP session.

If UDP still fails, the app sends the current picture as a reliable still. This covers a scene that stops moving at the interruption. For the next change, the app requests a new independent picture from the running hardware encoder. It checks the Annex B parameter sets and first video slice before it can send that picture over the pinned TLS connection. If the request fails or the encoder cannot supply the picture, the app releases the encoder, sends a still and starts fresh on the next change. The existing check for stale pictures remains in effect.

## Results

Times are in milliseconds. Each entry averages two shares. **Visible gap** measures the interval between first seeing the last distinct UDP video picture and first seeing a new TCP video picture on the game desktop. An intermediate still can be visible during that interval. **Reply gap** starts when the relay has the game's reply for the recovery still and ends when it has the reply for the first accepted TCP video picture. Both metrics use the PC clock.

| Game | Handset | Visible gap, cold | Visible gap, reuse | Reply gap, cold | Reply gap, reuse |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 139.5 | 128.9 | 65.7 | 35.7 |
| PengVIn | REDMAGIC | 242.9 | 114.5 | 182.8 | 53.6 |
| Vodka | Fold7 | 107.8 | 99.2 | 65.4 | 33.5 |
| Vodka | REDMAGIC | 294.3 | 142.3 | 178.8 | 56.0 |

The 16 comparisons all recovered picture 36 on UDP. The game accepted every UDP picture from 1 through 84. In every case the sender made four unsuccessful attempts for picture 85, including the original write, then switched to the reliable path. Every transition had a matched picture 84, a subsequent matched TCP picture and no unreadable observations between those two matches. The still itself appeared in 14 of the 16 samples. We used the same visible-gap definition for all 16.

The two REDMAGIC cold runs on Vodka measured 248 and 341 ms. With reuse they measured 167 and 118 ms. Cold setup alone took 73 and 90 ms. Reuse avoided those setup calls. The relay can still skip stale pictures and the recorder can miss short-lived frames. We cannot assign the full improvement to encoder creation.

In the **Last stream** dialog on both phones after the PengVIn runs, we verified one successful packet retry, one switch, the reason **Send queue full** and H.264 over TLS.

## If the encoder cannot supply the keyframe

Two extra Vodka shares deliberately withheld the requested sync picture from validation. The app rejected it locally, sent a second still and recreated the encoder before sending more video. The relay recorded two successful still replies followed by an accepted independent video picture. Both phones resumed motion. The visible gap was 213 ms on Fold7 and 401 ms on REDMAGIC. These slower recovery checks are separate from the comparison above.

The 16 timed comparisons used the first build 45 preview. A review then found that an error uploading the replacement still could reach the generic codec failure handler and trigger another upload. The final code sends the replacement from the error handler itself. The two additional checks used that revision. The tests withheld a keyframe and kept TLS available. They did not simulate a second failure during the replacement upload.

## Conditions and limits

- We used private Linux game sessions with PengVIn 0.3.3 and stock Vodka under Proton Experimental. Vodka used the reference queue, two game swapchain buffers and three frames of Proton latency. Both runners used packaged plugins. The relay and Android preview included timing probes. The phones played the same [moving 25 fps camera recording](camera-latency.md) inside the Android tile. This measures display of recorded motion in the game. It excludes physical camera sensor delay, panel scanout, physical touch and battery consumption.
- Fold7 used its cover screen with wireless debugging. REDMAGIC used USB debugging. The recorder checked both Wi-Fi routes, an established phone connection and empty ADB forwarding and reverse lists. The desktop recorded to RAM with the local model paused. The study used one game process per runner, repeated shares with a new single-app grant and both policy orders per phone. Short trials do not establish long-term stability.
- The test preview injected a single zero-byte write on picture 36, then persistent zero-byte results on picture 85. Only the specified writes were simulated. The network, encoder, remaining UDP packets, TLS fallback, game decode and desktop display were live. Both policies used the same startup and short retry code. Cold released the encoder on fallback. Reuse kept it ready. The cold comparison isolates the cost of restarting the encoder.
- This fault models one possible explanation for the [build 44 incident](queue-44.md). The original error type remains unknown. These tests cannot estimate how often this will happen naturally. An actual interruption halfway through a picture may leave incomplete fragments at the receiver.
- We matched the timestamp drawn in the moving footage against the encoder input and captured desktop strip. The CSV uses capture midpoints. A still may pass between observations or never appear. In those cases the duration from first seeing the still is blank. Small differences within a desktop frame need more repetitions.

## Package and upgrade verification

The signed build 45 APK has SHA-256 `89ca873ac045ffebb4a5d0b025ff2c0648199b503fb01fd75bd4f4e4c52ed778`. The native relay served the same bytes in a disposable Android emulator. We paired the previous signed build from `eba937d`, installed build 45 over it and observed authenticated polling without another pairing prompt. The [sharing test](../android/tests/share_emulator.py) also verified two sharing grants, replacement of a prior battery report, confirmation of fresh pairing links and rejection of malformed pasted links. This loopback test used emulator port reversal and JPEG. The physical Wi-Fi measurements above used neither ADB forwarding nor reversal.

The normal timing preview and the signed APK omit the test setting for withholding a keyframe. We rebuilt both timing previews from `ecd9a3f` and compared the fallback preview’s DEX byte for byte with the one used in the two rejection trials. The package, native smoke tests, QR and pinned TLS checks passed. We removed the test apps, verified the installed package lists and compared both original save sets with pre-test hashes.
