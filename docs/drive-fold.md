# Driving across a physical Fold7 display change

**December 28, 2026 · Local 1.0.0 preview.** With build 48 on the Fold7, the dashboard showed **47 km/h, keep left in 140 m, 1.2 km remaining** before opening, on the inner display and again after closing. The game host was simulated. These checks exercised Android and the native relay over router Wi-Fi. For driving in the games see the [vehicle switch tests](vehicle-switch.md).

## What the handset showed

![Fold7 cover showing the speed, keep-left arrow, turn distance and remaining road distance](images/drive-48-cover.png)

![Fold7 inner display showing the same readings with the speed and guidance spaced apart](images/drive-48-inner.png)

The owner opened and closed the Fold7. We sampled Android's posture, foreground activity, process and display size. At each settled position we compared the accessible description and the dashboard crop, and checked the four visible standby buttons for overlap, touch size and rendered text. The images above exclude the rest of the handset screen.

| Observation | Rendered pixels | Effective density | Standby actions | Shortest button height |
| --- | --- | ---: | --- | ---: |
| Fold7 cover, before | 1080 × 2520 | 420 dpi | Two rows | 126 px |
| Fold7 inner, landscape | 2184 × 1968 | 334 dpi | Two pairs with centre space | 100 px |
| Fold7 cover, after | 1080 × 2520 | 420 dpi | Two rows | 126 px |
| REDMAGIC, portrait control | 1116 × 2480 | 460 dpi | Two rows | 138 px |

The two cover crops were byte-identical. The app process survived. The activity temporarily lost foreground status during closing, then resumed. The Fold7 opened new status connections. The test host saw no additional video request during that cycle. The REDMAGIC remained connected. Both phones then showed a new direct bearing ahead left at 115 m, cleared an expired reading and restored the original turn. The readings after closing rule out a frozen last picture. The samples cannot rule out a brief flash or measure the exact interruption.

## Why a wake attempt matters

During a first cycle on build 47 the owner saw guidance on both displays. We also observed several touch events in the preview, video requests and sleep/resume transitions. A later cover check showed **Tap to reconnect** and missed the next turn. Simulating a successful video open and stow restored it. That run alone could not isolate a hinge problem.

We then tapped the standby wake hint while the host kept the game phone hidden, reported no video viewer and continued sending valid vehicle readings. On a disposable foldable Android 16 emulator, build 47 failed to show the new keep-right instruction in the 15-second wait. Build 48 returned to standby and displayed **Keep right in 459 ft** without sending a game command. The same input on the Fold7 cover and REDMAGIC previews produced a new **113 km/h, keep right in 435 m, 38.4 km remaining** reading. Both later accepted a change back to the first turn. A separate physical fold on build 48 followed that recovery.

With the dashboard enabled, the app now returns the connection to standby after at least 3.5 seconds of overlapping, fresh vehicle reports while waiting for an unavailable viewer. It waits for a qualifying status update, so this is a minimum interval. An open phone, a sent wake command, a prompt, a missing visibility flag or an expired reading prevents this fallback. It does not stow the phone to recover. Build 49 also checks that the client actually uses header authentication. A legacy URL client cannot subscribe, even when a server advertises support. The [session tests](../android/tests/SessionTest.java) cover these conditions.

During fixture development we found that HTTP polling omitted the vehicle while the WebSocket still advertised it. The app interpreted each poll as a vehicle exit. Both versions in the controlled comparison used the [corrected fixture](../android/tests/emulator.py) with consistent readings on both paths.

## Short windows at 200% text

Build 46 lost the in-app call actions at 960 × 840 and 1080 × 960 in a resized Android 16 emulator. A 1728 × 930 window exposed only 78 pixels of a call button at 480 dpi. At the smallest size, Android could report the full standby button bounds even when their labels were clipped.

The compact layout uses the available height after insets. It can move the shortcuts into one row, temporarily give the window to a prompt and restore the shortcuts afterward. A density change can retain old pixel heights, so the app reapplies the 52 dp prompt button height.

| Build 46 · clipped call | Build 49 · buttons restored |
| --- | --- |
| ![Only the caller's name and standby shortcuts are visible](images/drive-46-call.png) | ![The incoming call has both Decline and Answer buttons](images/drive-49-call.png) |

The [compact test](../android/tests/dashboard_emulator.py) uses a disposable Android 16 foldable with notifications denied. It checks painted labels and at least 48 dp of clickable area, taps **Decline** on the incoming call and **Later** on a timed message, verifies exactly one intended response per tap and waits for the route to return. It then checks the wide display again. The [foreground test](driving.md#verification) covers the unavailable viewer, expiration, connection loss, route replacement, exiting a vehicle and resuming the app.

## Signed package checks

Build 48 passed all three short-window cases and the foreground recovery check. A separate signed upgrade from build 46 to build 48 retained the pairing and the choice of miles. Build 49 adds the legacy-client guard. Its foreground test passed the unavailable viewer, expiry, connection loss, vehicle exit, backgrounding and dashboard-disabled message checks. Its 16 session cases include an already sent wake, a game-opened session and a legacy client against a host that advertises header support.

The signed build 46 to 49 upgrade also kept pairing, notification denial and miles. All three compact sizes passed after the upgrade. We observed timeouts in earlier emulator attempts, including a host emulator process exit with a crash dump. We repeated the foreground and compact runs in fresh emulators and ran the final upgrade and compact check alone. Only the completed runs count as passes. The cause of the emulator failures is unresolved.

## Limits of this check

Both physical phones used temporary application IDs. Their Android bytecode and compiled resources matched the signed APK for the corresponding build. The relay used QR pairing and pinned TLS. The Fold7 used wireless ADB and the REDMAGIC used USB for inspection and setup. There were no ADB port mappings on the phones. Notifications stayed disabled. We removed the previews, compared the existing package paths and versions and stopped the test listeners.

The physical comparison covers one settled return on build 48 with controlled guidance and a landscape inner display. It does not establish reliability over repeated hinge cycles, a portrait inner display, live junctions or every device's lock and cover-screen policy. The emulators use local test connections and synthetic readings.
