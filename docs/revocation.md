# Pairing recovery · build 32

[How to remove a pairing](guide.md#remove-a-pairing)

Build 31 could say “All devices unpaired” and erase the phone's pairing even if the PC never changed access. On an Android 16 emulator the signed app showed that message after an ordinary status response. The previous web client discarded its token on a network error. The native proxy treated an empty HTTP 200 as confirmation.

Build 32 checks for HTTP 200 with both `ok` and `unpaired` set to the JSON boolean `true` from the game. The native relay checks the reply before invalidating the code and restarting. The local desktop page checks the relay's own acknowledgement. A failed request leaves the saved pairing available for retry. A missing acknowledgement cannot establish whether the PC changed its credentials.

## Physical upgrade and recovery

The Fold7 and REDMAGIC 9 Pro ran separate preview installs. Each phone redeemed its own one-time QR link on build 31 and upgraded in place to build 32. The test used the packaged Linux relay, a disposable game protocol fixture and HTTPS over the normal Wi-Fi router. Both routes used wlan0. ADB supplied the decoded links, drove the UI and checked preview preferences. Forward and reverse lists were empty. No production pairing was used.

| Operation | Result |
| --- | --- |
| Upgrade both previews | The saved address, certificate pin, token and PIN matched before and after the upgrade. |
| Fold7 received a generic success from the game fixture. REDMAGIC received HTTP 503. | Each phone showed an unconfirmed result. Both retained their pairing across a forced restart. The relay still accepted the saved credentials. |
| Forget on REDMAGIC | The phone returned to setup after restart. All four saved values were absent. The fixture received no extra unpair request. Both previous credentials still worked at the relay. |
| Pair REDMAGIC again, then confirm rotation on Fold7 | The fixture replaced its credentials. The relay closed, the paired marker disappeared and the Fold7 returned to setup without saved credentials after restart. |
| Restart the relay and check the old credentials | Both returned HTTP 403. After each phone redeemed a fresh code, its new credentials returned HTTP 200. |

The checks replayed saved preview credentials against the relay's HTTPS status endpoint. Android devices on this relay share a pairing. Two rejected requests verify both saved copies. They do not establish per-device revocation. The fixture simulated the game responses. No live PengVIn or Vodka pairing was revoked. The physical run preceded the final desktop confirmation dialog change. The preview apps and temporary pairing material were removed.

## Chromium on Linux

Chromium 159 exercised the packaged helper on loopback with a temporary profile and the same game fixture. In a 730 × 390 window the initial build placed the last button outside the visible area. Clicking it failed. The web setup form now scrolls, and its status scrolls into view.

To repeat, open the web client, pair and open Setup from standby. Cancel an unpair, then confirm one against a fixture returning an ordinary status. Check that the message stays visible during a reconnect. Reload, forget the pairing, reload again, pair and confirm a successful unpair. The sequence passed with 247 and 777 CSS pixels of available height. At 247 pixels, the failure message occupied pixels 61–93 and success occupied 61–79. The desktop setup page also passed cancel, failure and retry with a confirmed rotation.

## Regression coverage

- `bash scripts/check.sh` runs the native, web and game tests. The shared Rust server test exercises actual credential rotation and active stream termination. Go tests reject missing, malformed, oversized and negative replies. The web harness checks cancellation, retry, concurrent requests, other tabs, socket reconnects and late QR responses.
- After packaging, `python3 scripts/test-native.py --packaged` exercises the desktop endpoint on the Linux binary, including an ordinary status reply followed by confirmed rotation.
- `IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/unpair_emulator.py` exercises the bundled signed APK on a disposable Android 16 emulator. Only this emulator test uses an ADB reverse tunnel. It checks an unconfirmed response, authenticated restart and local removal.

The automated Node tests use simulated DOM events. The Chromium run used a real layout engine and WebDriver clicks. Touch scrolling on a phone browser, the Windows helper and a link loss immediately after the game saves new credentials still need end-to-end checks.
