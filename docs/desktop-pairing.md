# Camera-free pairing and replaced codes · 1.0.0 preview

For instructions, see [Pair Android without a camera](guide.md#pair-android-without-a-camera).

## What changed

Previously, desktop setup checked the last Android or browser code issued by the relay. A second tab could replace a code while the first tab still showed its old QR image. Pairing on the second tab could then show a success message on both.

Each desktop QR response now carries an independent identifier. Setup sends it back in a header on each status poll. If the code has been replaced, the page removes the old QR and link and explains how to start again. The same check works when the Android tile replaces a desktop code. Web and Android timers stay independent.

**Show private link** requests the current Android link from the PC's loopback setup listener. The request must match the active desktop code. The relay checks that the saved pairing is current and refuses links issued by the game tile. Showing a link does not issue or redeem a code. The relay sends the link in a non-cacheable response body. The page keeps it out of navigation URLs and browser storage. Switching tabs clears the field. Only an explicit copy action writes to the clipboard. The page cannot erase clipboard history or copies you transfer elsewhere.

## Reproducible checks

- `scripts/check.sh` covers replacement and redemption, a competing in-game code, access restrictions, clipboard denial, delayed responses, and switching away while a request is in flight.
- `python3 scripts/test-native.py --packaged` checks the Linux package, including replacement, APK download, certificate matching, live port changes, and missed credential rotation.
- `python3 scripts/test-setup.py --expiry` uses a temporary Chromium profile. Keyboard navigation reached the private link and selected its contents. The text matched the decoded QR image. Copy succeeded. At 320 CSS pixels wide, both link buttons were at least 44 pixels high and the page fit without horizontal scrolling. A second issuance cleared both the field and QR, and the old code failed. A separate 61-second wait verified expiry. The browser ticket remained usable. Browser setup also worked with Android disabled.
- `python3 android/tests/share_emulator.py` used a disposable Android 16 emulator, the signed build 51 APK and a source-built relay with a simulated game. The test compared the link with the QR pixels, rejected malformed input and checked that the relay waited for confirmation before accepting a pasted link. This loopback fixture uses ADB reverse.

## Packaged game checks

On December 28, 2026 the local build produced the same nine release files in UTC and Pacific/Honolulu. These checks identify the tested packages by SHA-256.

| Artifact | SHA-256 |
| --- | --- |
| PengVIn Linux x86-64 archive | `6c82ff99effeba2248012236b81de9fbcd102e718e42b5f73febfb9210470980` |
| Managed Linux relay | `bbcf3ae7b95f6a7bdac81df3a531bd0e4ed4d6e6ad9334b41901841254275fb4` |
| Vodka VISE archive | `5aa0f97e39d02b243a8465b8d86070fe13785b4905ff21730aad3ae4d32ced38` |
| Android build 51 | `ba26e79f1c5b5414e8cf46da176722a72beb58089638302895f36b5c67403c02` |

For a live check, use [an isolated profile and disposable Android 16 emulator](camera-signed.md). Start the game with the viewfinder open. Use a fresh desktop browser profile and install the APK served by that game's setup page. Follow [the private link instructions](guide.md#pair-android-without-a-camera). Check that the app displays the expected HTTPS address before confirmation, that the PC clears the private link after confirmation and that the game viewfinder returns after force-stopping and reopening the app.

We ran this check in isolated profiles with the in-game camera open. The PengVIn 0.3.3 process used the packaged Linux helper. Stock Vodka under Proton used the packaged VISE plugin with its embedded relay. We compared the running helper and loaded plugin with the builds above. Each game served the same signed APK to a fresh emulator. The emulator connected to the PC's LAN address over its virtual network without ADB forwarding.

| Game | How the test entered the link | Result |
| --- | --- | --- |
| PengVIn | Sent the desktop link as simulated keyboard input | The proposed address matched. The PC reported acceptance and cleared the link only after confirmation. The viewfinder returned after app restart. |
| Vodka | Tried simulated typing twice, then used Android Paste | The first attempt failed the review assertion. On the second the field contained 156 of 161 characters before review. Paste delivered all 161 characters and the app showed the expected address. Confirmation, desktop clearing and reconnection to the live viewfinder passed. |

The first Vodka failure did not record input length, so its cause is unresolved. For the successful Vodka run a temporary app placed the desktop text on the emulator clipboard. The automation checked the text twice before tapping **Review pairing link**. The desktop link never appeared in the test report. The emulator and clipboard fixture were discarded after the run. Both isolated game installations were restored, and all 108 live save hashes matched.

These runs checked setup and reconnection. They did not measure physical handset Wi-Fi performance, test a cross-device clipboard service or exercise the new link on the Fold7, REDMAGIC or Bogdy. Browser checks used Chromium. Screen-reader announcements and other browsers still need hands-on checks.
