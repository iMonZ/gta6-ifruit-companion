# v0.9.0 release checks

All four combinations completed secure in-game pairing and displayed advancing video. Each run used a copied game profile with a separate save directory, the packaged desktop plugin and the packaged Linux relay on a private Wi-Fi router. PengVIn used the phone app API. Stock Vodka used VISE under Proton. The test machines ran the desktop game at 1920 × 1080 with frame generation disabled.

## What reached the game

| Runner | Android handset | Distinct source timestamps in 15 seconds | H.264 pictures sent during the whole share | UDP feedback median / p95 | Mean payload |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 320 | 466 | 31.1 / 37.7 ms | 1.90 Mbit/s |
| PengVIn | REDMAGIC 9 Pro | 311 | 489 | 32.2 / 64.1 ms | 1.85 Mbit/s |
| Vodka | Fold7 | 346 | 495 | 30.7 / 33.7 ms | 1.89 Mbit/s |
| Vodka | REDMAGIC 9 Pro | 312 | 464 | 32.2 / 65.5 ms | 1.84 Mbit/s |

We decoded the QR from the game window, opened the link on each handset and confirmed it in the app. We selected the single test app playing moving camera footage with a timestamp stripe. Auto used encrypted UDP for video in every run. JPEG stills used TLS. Direct Wi-Fi routes and TLS sockets were checked before and after sampling. ADB handled the links, UI and timing checks without forwarding the game connection.

The desktop count includes distinct high-contrast timestamps decoded from the game window crop within the handset clock range. None went backwards. Sampling misses some pictures. The other columns come from **Last stream** over 18.8 to 20 seconds including startup and shutdown. Feedback measures upload to reading the relay acknowledgement, using up to the last 256 samples. It excludes display time.

## Scope

- The physical phones ran a separate package with identical executable DEX to the release. This preserved existing apps and pairings. The temporary app and player were removed. Original companion package paths, movie lists and all 108 original save hashes matched after testing.
- The signed app upgraded from the published v0.8.0 APK on a disposable Android 16 emulator and retained its pairing. Separate checks exercised rejected credentials, unsuccessful revocation, local removal and review of pasted pairing links.
- Chromium exercised secure code expiry and replacement, port conflicts and setup with Android unavailable. The physical runs used an external copy of the packaged relay. They did not test first-launch browser automation.
- One short check per combination establishes basic operation. It does not measure physical touch-to-display latency, battery drain, long-session stability or native Windows compatibility. No automatic TCP switch occurred during these samples. See the [transport studies](adaptive-video.md) for earlier comparisons.
