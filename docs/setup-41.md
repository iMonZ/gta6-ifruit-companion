# Installation and pairing · build 41

A player installing Android used to land on a page offering **Open & pair**. That action connected through the web service, so **Share to game** was unavailable. The [setup guide](guide.md#scan-the-qr) now has three paths.

| On the PC | What the phone receives | Result |
| --- | --- | --- |
| Install Android app | A download URL with no fragment | Download the signed APK, then return to the PC for pairing. No timer runs during installation. |
| Pair Android securely | A single-use link with the Android address and certificate fingerprint | Review the PC address and confirm within 60 seconds. Screen sharing also requires a supported runner and Android consent. |
| Pair a browser | A single-use web link | Choose **Use the web companion** within five minutes. The compatibility option can open Android on this connection without screen sharing. |

The in-game Android tile still issues a secure code directly. The app accepts the same link from a scanner or the address field. When you paste a link, **Review pairing link** replaces the editable address with the proposed PC address for confirmation. Saved credentials from a previous connection stay separate. **Pair this phone** redeems the code. If the link has expired, request another one on the PC.

The installer QR does not revoke a pending code. Keep the pairing codes private. To invalidate a pending code, issue another of the same type. The web server uses HTTP by default. Use a trusted network for installation or transfer a trusted copy of the signed APK from the PC.

## Checks on the local preview

- The packaged Linux relay returned exactly the public setup address for installation. It preserved existing browser and secure codes. The native fixture decoded all three QR images, compared both APK downloads with the signed file, checked the certificate fingerprint and countdowns, and rejected replaced and reused codes.
- Headless Chromium reached secure pairing with the keyboard. The test decoded the rendered QR pixels, switched between install and browser links twice in one tab at 320 CSS pixels wide, and redeemed a browser code. It repeated the browser flow with the Android listener disabled. This exposed a bug where the page kept showing the download offer after a fragment-only navigation. The page now reacts to the change and ignores late responses from the previous offer.
- In a real-time expiry check, Chromium hid an expired Android code. After 61 seconds the relay returned HTTP 403 for that ticket. Requesting a replacement Android QR produced a different code and the pending browser code still worked.
- A disposable Android 16 emulator installed signed build 40, paired over pinned TLS, upgraded to 41 and resumed authenticated polling. It shared the test grid twice. A fresh scan still requested confirmation. With saved credentials already on the form, an incomplete link produced an error. Entering the complete link revealed the encrypted connection and PC address. The relay still reported the ticket unused. A separate confirmation consumed it and authenticated polling resumed.
- The package check covered all nine local release files. The APK SHA-256 was `619bcc1df2a77c8437b1fb9ad279337ff4610f015ccc5ebdde6565981df6c407`.

These checks used loopback and a disposable game fixture. The emulator used ADB reverse for its fixture only. It entered the link as text, without exercising a particular scanner or clipboard. Physical scans, native Windows setup, screen-reader behavior and phone package-manager prompts remain unverified for this build. The [moving-footage measurements](startup.md) used the build 40 streaming implementation. Setup changes in build 41 have no new performance measurements.

## A text arriving during a call

The broader Android checks exposed a [standby call](guide.md#taking-calls-from-standby) layout problem. At 1080 × 2160, 420 dpi and 105% font size, the call occupied 402 of the card area's 876 pixels. Centering the call left 237 pixels below it. After two 32-pixel gaps the preview had only 173 pixels. The message was hidden until the call ended.

The app now places one third of the spare height above the call, reserving the rest below it. At the same size that gives the text preview 252 pixels after spacing. This position depends only on the available space and the call height. Receiving or dismissing a text cannot move the call controls. The card can still be hidden if the window is too short for a single line and its header.

On the signed build, the isolated Android 16 test passed a held Answer while a text arrived. The preview appeared below the connected call. Dismissing the preview left the Hang up button at the same coordinates. The fixture also checked text expiry, landscape rotation and overlapping call and reply prompts.

The full Android 16 suite passed on a single emulator, including the simultaneous text and call, standby reconnect and return to video. An earlier run ended on a termination signal. A run alongside another emulator timed out waiting for an ADB swipe. The successful run used the same six-second timeout. The cause of the interruptions remains uncertain.

## Repeat locally

Use the [development instructions](development.md) to build the release and prepare the Android 16 emulator. Save the previous signed APK outside the output folder before packaging. Point `IFRUIT_UPGRADE_FROM` to that file for the upgrade case. The browser test needs Chromium, a matching ChromeDriver and `zbarimg` on PATH.

```sh
python3 scripts/release.py verify
python3 scripts/test-native.py --packaged
python3 scripts/test-setup.py --expiry
python3 android/tests/share_emulator.py
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/emulator.py
```
