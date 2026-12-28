# Pairing recovery

[How to remove a pairing](guide.md#remove-a-pairing)

Build 31 could say “All devices unpaired” and erase the phone's pairing even if the PC never changed access. On an Android 16 emulator the signed app showed that message after an ordinary status response. The previous web client discarded its token on a network error. The native proxy treated an empty HTTP 200 as confirmation.

Build 32 checks for HTTP 200 with both `ok` and `unpaired` set to the JSON boolean `true` from the game. The native relay checks the reply before invalidating the code and restarting. The local desktop page checks the relay's own acknowledgement. A failed request leaves the saved pairing available for retry. A missing acknowledgement cannot establish whether the PC changed its credentials.

## Physical upgrade and recovery · build 32

The Fold7 and REDMAGIC 9 Pro ran separate preview installs. Each phone redeemed its own one-time QR link on build 31 and upgraded in place to build 32. The test used the packaged Linux relay, a disposable game protocol fixture and HTTPS over the normal Wi-Fi router. Both routes used wlan0. ADB supplied the decoded links, drove the UI and checked preview preferences. Forward and reverse lists were empty. No production pairing was used.

| Operation | Result |
| --- | --- |
| Upgrade both previews | The saved address, certificate pin, token and PIN matched before and after the upgrade. |
| Fold7 received a generic success from the game fixture. REDMAGIC received HTTP 503. | Each phone showed an unconfirmed result. Both retained their pairing across a forced restart. The relay still accepted the saved credentials. |
| Forget on REDMAGIC | The phone returned to setup after restart. All four saved values were absent. The fixture received no extra unpair request. Both previous credentials still worked at the relay. |
| Pair REDMAGIC again, then confirm rotation on Fold7 | The fixture replaced its credentials. The relay closed, the paired marker disappeared and the Fold7 returned to setup without saved credentials after restart. |
| Restart the relay and check the old credentials | Both returned HTTP 403. After each phone redeemed a fresh code, its new credentials returned HTTP 200. |

The checks replayed saved preview credentials against the relay's HTTPS status endpoint. Android devices on this relay share a pairing. Two rejected requests verify both saved copies. They do not establish per-device revocation. The fixture simulated the game responses. This fixture run used no live game pairing. This build 32 physical run preceded the final desktop confirmation dialog change. The preview apps and temporary pairing material were removed.

## Chromium on Linux

Chromium 159 exercised the packaged helper on loopback with a temporary profile and the same game fixture. In a 730 × 390 window the initial build placed the last button outside the visible area. Clicking it failed. The web setup form now scrolls, and its status scrolls into view.

To repeat, open the web client, pair and open Setup from standby. Cancel an unpair, then confirm one against a fixture returning an ordinary status. Check that the message stays visible during a reconnect. Reload, forget the pairing, reload again, pair and confirm a successful unpair. The sequence passed with 247 and 777 CSS pixels of available height. At 247 pixels, the failure message occupied pixels 61–93 and success occupied 61–79. The desktop setup page also passed cancel, failure and retry with a confirmed rotation.

## In-game recovery · build 33

A second phone on build 32 displayed “Stream paused” after the other phone revoked access. Its watchdog could replace a status rejection with a reconnect prompt. An Android 16 fixture also kept sending frames after rejecting status, and the old viewer stayed open. Build 33 retires the viewing session on HTTP 401 or 403 from the current status request, even with a picture available. It stops automatic foreground polling and shows **Pairing rejected**. The user can review the saved PC, retry manually or pair again. A missed frame, network failure or server loading response does not establish a rejection.

### When the relay misses a rotation

A separate control rotated credentials through the isolated game's own API while the relay continued to run. In the original PengVIn run the old credentials received HTTP 401 throughout a 13-second observation. The relay then accepted a new QR exchange but handed out the same revoked credentials. That new pairing failed its first status request.

The managed relay now checks the game file before issuing or redeeming codes and checks for a committed change every two seconds. A different valid token or PIN retires the helper so the game can restart it with current credentials. An incomplete file blocks new pairing without forcing a restart. The foreground Android client still requires an explicit rotation acknowledgement before reporting success. The check runs outside frame delivery. A standalone helper needs to be relaunched if it exits without a supervisor.

### Live test procedure

1. Install the packaged plugin into a private game copy with separate saves and a fresh pairing file. Use the helper started by the game. Check the game reports a visible phone and an active viewer. Pair separate Android previews on the Fold7 and REDMAGIC using one code per device.
2. To test a missed rotation, send the authenticated unpair request to the private game endpoint directly. Only the test client receives its response. Probe the relay with the previous Android credential about every 200 ms. Once the helper comes back, redeem a new QR, compare credentials and check access. Pair each phone again.
3. For normal removal, use **Unpair all devices** on REDMAGIC for PengVIn and on Fold7 for Vodka. Watch the game configuration change, check both old phone credentials against the restarted relay, read the other phone's status twice and pair both phones again. Probe about every 40 ms for this case.
4. Close the isolated processes and compare the original game saves against the pre-run hashes. Remove the preview apps.

The desktop used Linux. Vodka ran under Proton Experimental with VISE. Both phones used router Wi-Fi for the app, without ADB forwarding or reverse tunnels. The Fold7 used wireless ADB for instrumentation and REDMAGIC used USB. Both timed out connecting to TCP 9768 while TCP 53317 was reachable, so both game launches used `IFRUIT_ANDROID_PORT=53317`. No firewall change was made. A [follow-up check](android-port.md) found UFW drops on the default ports and tested changing the Android port from desktop setup.

### Results with the final build 33 relay

| Runner | Removal from Android | Rotation outside the relay | Receiving phone |
| --- | ---: | ---: | --- |
| PengVIn | 2.96 s | 3.43 s | Fold7 |
| Vodka with VISE | 0.20 s | 1.64 s | REDMAGIC 9 Pro |

The intervals run from observing the game file replacement or receiving the direct game response to observing **HTTP 403 at the replacement relay** with an old phone credential. They measure how soon a replacement endpoint was observed, with one run per cell. Revocation happened earlier. No frame timing is inferred from this test. In both direct runs, the first probe already received HTTP 401. In both normal runs, the original game credential returned 401 and its replacement returned 200 before the relay closed. The original relay forwarded the game's denial. The replacement rejected the old phone credential itself.

In both normal runs, the initiating phone received confirmation and cleared its local pairing. The peer retained the saved address and credentials, stopped viewing and displayed the rejection on two successive UI checks. Both copies of the prior credentials returned HTTP 403 after the helper restarted. Both phones paired again over Wi-Fi and returned to a visible phone with an active viewer. The original save hashes and installed companion package lists matched after cleanup.

Both direct runs returned a different phone credential on the next QR exchange and HTTP 200 on status. Both phones redeemed fresh codes against each game. This exercised a game-side rotation that the relay did not observe directly. It did not interrupt an actual handset POST in flight. The first Vodka launch stalled before opening a relay, with the last VISE entry at game UI page setup. A fresh launch succeeded. The cause remains open.

## Regression coverage

- `bash scripts/check.sh` runs the native, web and game tests. The shared Rust server test exercises actual credential rotation and active stream termination. Go tests reject missing, malformed, oversized and negative replies. The web harness checks cancellation, retry, concurrent requests, other tabs, socket reconnects and late QR responses.
- After packaging, `python3 scripts/test-native.py --packaged` exercises the desktop endpoint on the Linux binary, including an ordinary status reply followed by confirmed rotation and a separate file replacement without a relay acknowledgement.
- `IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/unpair_emulator.py` exercises the bundled signed APK on a disposable Android 16 emulator. Only this emulator test uses an ADB reverse tunnel. It checks both status rejection codes with video still arriving, stopped polling, manual recovery, an unconfirmed response, authenticated restart and local removal.

The automated Node tests use simulated DOM events. The Chromium run used a real layout engine and WebDriver clicks. Touch scrolling on a phone browser, the standalone Windows helper on Windows and actual Wi-Fi loss during an unpair POST still need end-to-end checks.
