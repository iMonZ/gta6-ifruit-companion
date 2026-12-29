# Browser video recovery · 1.0.0 preview

If you see **Reconnecting video…**, let the image return before you use the controls. Check the game before repeating an action. Reload the tab if the game has resumed and the picture stays frozen. A still phone screen can legitimately send no pictures.

## Why this changed

We ended a working MJPEG response while keeping the control WebSocket open. Chromium, Firefox and WebKit all left the last picture visible. None fired an image error. The browser still accepted input. Waiting for another image load or a resource timing record also gave different results across engines.

The web client now reads the JPEG stream directly. WebKit rejected a fetch of the multipart response. The Go and Python relays therefore return the same framed bytes as binary data when the request explicitly accepts `application/octet-stream`. Ordinary image viewers and Android keep the existing multipart response. The browser sends its video credentials in the authorization header. This does not encrypt HTTP.

- Decode one JPEG at a time and keep only the newest waiting picture. Read the declared size, up to 4 MiB, without waiting for another boundary.
- On end of stream, malformed data, failed decode or a read error, cancel the gesture, hide the picture and retry. Backoff starts at 350 ms and doubles up to five seconds. A successful decode resets it.
- When the game phone is visible and the picture stops updating, check the game's frame counter. Two samples showing progress while the browser received no new picture trigger a restart. This check starts after 3.5 seconds and runs at 1.5-second intervals. A loading screen or static menu with no new game frames can stay connected.
- After four seconds of socket silence, send a ping. If no message arrives within two more seconds, retire that socket and resume the existing connection retry and HTTP status polling. Dashboard readings have their own [expiry](web-driving.md#regression-checks).

## Packaged relay with controlled interruptions

On December 28, 2026, three disposable headless Linux profiles connected to the packaged Linux relay on loopback. A fixture alternated two repository JPEGs every 100 ms. The table shows one run per engine from interrupting the **upstream** response until the browser had hidden the old picture, shown video again and decoded two different images after that. Times include browser automation and the fixture cadence.

| Engine | Clean response end | Upstream connection reset |
| --- | ---: | ---: |
| Chromium 159.0.8154.112 | 967 ms | 966 ms |
| Firefox 153.0 | 970 ms | 981 ms |
| WebKit 26.5 | 965 ms | 963 ms |

All three kept a static image and a quiet socket answering pings connected for 7.5 seconds. They recovered when frame production resumed without delivering any bytes on the old video connection. With no socket replies and replacement upgrades blocked, HTTP restored the dashboard. The socket reconnected when upgrades resumed. Keyboard unit changes caused no game actions. Checks covered 320 × 704, 412 × 915, 852 × 756 and 740 × 320 CSS pixels.

To repeat on Linux, build the packages and make Playwright and ws available to Node. We used Playwright 1.62.1 with its Linux Firefox and WebKit builds, ws 8.23.4 and system Chromium. On this Arch host we supplied the missing ICU 74, libxml2 and Flite libraries privately to Playwright WebKit. Omit CHROMIUM to use Playwright's Chromium.

```sh
node --test relay/test_web.cjs
CHROMIUM=/usr/bin/chromium node scripts/test-web-engines.cjs
```

Pass individual engine names to the second command for a subset. The fixture uses temporary pairing details and binds only to loopback. The JavaScript unit tests also exercise every byte split in a two-frame stream, invalid lengths, slow decodes, cleanup and the older image fallback.

## Live games on Linux

Each browser used a fresh profile and redeemed a one-time desktop link from the game package. The browser ran on the game PC and connected to its LAN address. We used PengVIn 0.3.3 on Linux and stock Vodka 0.9.0-rc.2 with VISE 0.9.8 under Proton. We checked the running PengVIn relay against the packaged executable and verified that Vodka loaded the packaged plugin.

In all six combinations the parked dashboard showed **0 km/h** and **Set a waypoint** at 360 × 820. Changing units by keyboard and resizing to 860 × 770 left the phone stowed. After returning to the narrow size, we woke the phone, checked that the browser decoded different 512-pixel-wide home images, opened Controls, chose **Stow** and saw the dashboard return in miles.

For the second pass we left the truck, paired again, opened Camera with a pointer tap, dragged horizontally and back, then chose **Exit**. We checked the game camera flag during the pan and confirmed that the phone returned to standby. The first PengVIn Camera attempt in the truck timed out. A repeat showed a padlock and **Unavailable** on the Camera icon. The first on-foot script also attempted to stow an already closed phone. We adjusted the script to check state after **Exit**.

The table counts browser image loads during one completed drag per pairing. To detect a static image, we also counted different 8 × 12 pixel samples of the decoded JPEGs. The automation sent 90 pointer moves with a 23 ms wait after each. The total durations varied with browser scheduling. These counts cannot establish display rate, motion accuracy or comparative latency.

| Game | Engine | Duration | Image loads | Different samples |
| --- | --- | ---: | ---: | ---: |
| PengVIn | Chromium | 3,040 ms | 78 | 78 |
| PengVIn | Firefox | 2,770 ms | 68 | 68 |
| PengVIn | WebKit | 2,294 ms | 63 | 61 |
| Vodka | Chromium | 3,140 ms | 124 | 124 |
| Vodka | Firefox | 3,043 ms | 123 | 123 |
| Vodka | WebKit | 2,329 ms | 96 | 95 |

## Coverage and package identity

The interruption tests used a fixture. The live game tests exercised normal connections. Neither measured physical display latency, handset battery drain or recovery on a mobile radio. Headless WebKit on Linux does not establish Safari behavior. Browsers without readable streams or abort controllers keep the native image fallback and may need a manual reload after a silent disconnect. Real phone browsers, tab suspension, screen readers, Bogdy, native Windows and long sessions remain unverified for this change. For the separate Android app tests, see [recorded movement over Wi-Fi](camera-pan.md).

After both runs, we restored the test profiles and compared all 108 live save files with their original hashes. They matched.

We built twice with UTC and Pacific/Honolulu and compared all nine checksums. Android stayed byte-identical to the preceding build 51 package. Tested file SHA-256 values follow.

| File | SHA-256 |
| --- | --- |
| PengVIn Linux archive | `2673ac25040b4f4b4f414b30590d359fd5b0aada5d42299082a2c4720f36d407` |
| Managed Linux relay | `7983e8c3252eb45c17d54cc8c00aa86ab57b32cddc69bd7f4261f4c07d6a6f3d` |
| Vodka VISE archive | `42fc0f7c22382798e6085a9bc562e4424ef4c3c5afa399a73455130f48bba80a` |

## Fold7 background and return over Wi-Fi

The next build changes how the browser leaves and returns to a page. Hiding the page cancels the active gesture, retires both connections and clears the picture and route. Returning opens fresh connections and waits for a status snapshot. A quiet socket can otherwise leave the dashboard blank until the next game event. A rejected pairing opens **Setup** and stops automatic retries. A network failure alone does not remove saved credentials.

On December 28, 2026, a temporary isolated WebView on the Fold7 cover display loaded the packaged Linux relay over router Wi-Fi. The phone reported Android API 37, WebView 161.0.8219.7 and 411 × 903 CSS pixels. We used a synthetic game endpoint with disposable credentials on the PC. It alternated two JPEGs at 10 Hz while connected. The PC answered locally on TCP 8768 but a phone request timed out. We ran the helper on TCP 53317 for this test. We verified the phone route through wlan0 and the peer address on the relay. No ADB ports were forwarded and no firewall rule changed.

| Check | Previous package from `32aa649` | Updated package |
| --- | --- | --- |
| Background video over a five-second interval starting 1.3 seconds after Home | 45 JPEGs, 2,422,092 payload bytes in one run | Zero pictures and zero payload bytes in both runs. Video and socket connections closed. |
| Return while first fresh picture is withheld | Reconnecting video after the long pause | Reconnecting video with the old image cleared, then fresh images in both runs |
| Change the route while hidden, return with only the opening snapshot available | Dashboard blank until periodic status pushes resumed | Turn left, 99 m, 415 m remaining in both runs |
| Terminate both connections and reject the pairing while hidden | Seven denied HTTP requests and still reconnecting four seconds after return with HTTP 401 | Setup visible after one rejection. No further requests in the three seconds after the prompt. One run each with HTTP 401 and 403. |

The first rejection trial only denied new requests. Existing connections kept working, so we explicitly ended them to model revocation. Counts cover JPEG payloads offered by the fixture to the relay. Wireless overhead and battery consumption were not measured. No game commands were observed. The preview was removed and existing companion package paths and movie lists matched their original values.

The updated [browser test](../scripts/test-web-engines.cjs) also passed in the three Linux engines above. It dispatches page events, checks both connections close, changes the route, rejects a pairing and accepts a successful manual retry. The Fold7 check used Android Home and return with an actual WebView. These checks do not exercise a mobile browser profile, folding, a device lock, REDMAGIC or gameplay on the new build. The live games table above describes the preceding package.

The Linux relay tested on the Fold7 has SHA-256 `f32c75c663a14920ab82821e09fe4d72ec8a4ee4e4220fb66b868302b262b5b3`. The APK remained byte-identical. Two package builds in different time zones matched for all nine artifacts.
