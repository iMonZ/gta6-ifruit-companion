# Pairing when the default ports are blocked

Follow [Android connection help](guide.md#if-android-pairing-times-out) to switch the native Android port while playing. Desktop setup can also save the bundled APK locally if the phone cannot reach the web download. A successful port change means the relay could listen on that port. Only a connection from the phone tests the network path.

## What blocked this PC

Both phones timed out reaching the default secure Android port (TCP 9768) in the [build 33 checks](revocation.md#in-game-recovery--build-33). The Linux kernel log recorded inbound UFW drops for both attempts on the Wi-Fi interface. The two phones also timed out reaching the web installer (TCP 8768) in a separate check, with a matching UFW drop logged on that port.

TCP 53317 reached the test relay from both phones. This PC already had firewall rules for TCP and UDP on that port and no other listener was using it. This was a local test choice. Other applications may need that port. The defaults and firewall rules were left unchanged.

## Packaged game checks

We used separate disposable game copies, the v1.0.0 candidate PengVIn Linux archive and Vodka VISE ZIP under Proton, and a separate Android build 33 preview on a Fold7 and REDMAGIC 9 Pro. Both phones used router Wi-Fi. ADB used wireless debugging on Fold7 and USB on REDMAGIC. Forward and reverse tunnel lists were empty.

| Check | PengVIn | Vodka |
| --- | --- | --- |
| APK from the desktop URL matched the signed package byte for byte | Passed | Passed |
| Invalid input, occupied port and cancellation left the original address selected | Passed | Passed |
| Switch from 9768 to 53317 in the running game, release 9768, save the new setting and show a secure QR | Passed | Passed |
| Pair each phone with its own QR and verify authenticated status, active game viewer and Android phone controls | Both passed | Both passed |
| Restart the game, wake both apps and verify saved address, credentials and controls without scanning again | Both passed | Not run |

Chromium automation decoded the rendered QR pixels and opened the resulting link in the preview over ADB. The app completed pairing over Wi-Fi. This did not test an optical scan, installation of the downloaded APK on a handset, native Windows, UDP performance or video recovery during a port change. After testing, we removed the previews, checked package lists and verified the original save hashes.

## Regression checks

- Go tests exercise an occupied port at startup, rollback after a failed save, preservation of the old QR on failure, certificate continuity, UDP shutdown and rejection of changes from the web listener or another origin.
- Browser tests exercise the launcher override, confirmation, failed requests and fresh code generation. The desktop endpoint is restricted to local setup.
- After packaging, run `python3 scripts/test-native.py --packaged` to check both APK routes, port conflicts, listener replacement, saved settings across restarts, restoring the default and single-use secure codes on the Linux binary.

Moving the listener preserves the certificate and credentials. [Unpair all devices](revocation.md) is a separate operation.
