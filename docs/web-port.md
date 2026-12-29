# Changing the browser and APK download port during play

Use [Browser and download connection help](guide.md#if-the-browser-or-apk-download-page-will-not-open) if the phone cannot reach the web page. Use [Android connection help](guide.md#if-android-pairing-times-out) for secure Android pairing. The two settings are independent. Only the local desktop setup page can change them.

## Fold7 on router Wi-Fi · December 28, 2026

We tested the v1.0.0 candidate Linux PengVIn archive and stock Vodka 0.9.0-rc.2 with VISE under Proton in isolated game copies. The PC already allowed TCP 53317 on this network. We left firewall rules alone. Pick an available port allowed on your own trusted network.

| Running game check | PengVIn | Vodka |
| --- | --- | --- |
| Change 8768 to 53317 in desktop setup, read the new install QR and verify saved setting | Passed | Passed |
| Pair a fresh Fold7 WebView on 53317, read the stopped vehicle dashboard and switch to miles without waking | Passed | Passed |
| Wake the in-game phone, show at least three image loads, then send the preview Home | Passed | Passed |
| Natural image width, awake → hidden → back | 512 → 0 → 512 px | 512 → 0 → 512 px |
| Stow the game phone and return to the dashboard in miles | Passed | Passed |
| Restore 8768, verify the install QR and removal of the custom setting | Passed | Passed |
| Secure Android address before, during and after | Same PC, TCP 9768 | Same PC, TCP 9768 |

Chromium automation decoded the desktop QR pixels. A temporary app loaded the resulting one-time browser link into a separate Android WebView on the Fold7 cover display. We checked the phone's Wi-Fi route, live TCP connections from the handset and the game's own status. ADB carried test commands over Wi-Fi. Forward and reverse tunnel lists were empty. One TCP connection remained established in the hidden sample on each runner. Clearing the image does not establish that all sockets closed or measure power consumption.

After each game we removed the preview. We restored the test profiles and plugins and checked both save trees, 108 baseline hashes, handset package paths and movie lists. The REDMAGIC was locked and did not run this test. We did not test an optical scan, a user's installed browser, a live encrypted Android video stream across a change, native Windows or a phone APK installation. The web tests used HTTP on a private network. The secure Android endpoint has its own pairing procedure.

## Reproducible checks

- Run `go test -race ./...` in `pengvin/ifruit-companion/native`. The web port tests cover invalid requests, launcher control, occupied ports, failed settings writes, existing client disconnection, stale codes and a pending Android code that still works after a web change. They also cover startup with an unavailable saved port and local recovery.
- After packaging, run `python3 scripts/test-setup.py --expiry`. The Linux relay and Chromium test checks cancellation and conflicts against the displayed QR, decodes a replacement code, checks that the installer matches the packaged APK byte for byte and restarts the managed relay on the saved port. At 320 CSS pixels wide it checks horizontal fit and a minimum control height of 44 CSS pixels.

The game runs used the PengVIn archive with SHA-256 prefix `c8f412521229de7d` and the Vodka VISE ZIP with prefix `5eed0dfb9ea5cdda`. After the runs we corrected the bundled port instructions. Comparing archive contents showed only the PengVIn README, its manifest entry and the Vodka installation guide changed. All executable files and the APK matched byte for byte. Two builds of the final archives (`4fa02f12de380ebe` and `eb74ca64a7d26a4e`, respectively) produced identical checksum manifests.
