# Driving dashboard preview

The dashboard uses the position of your player in the game. You do not need phone location access.

1. Pair the Android app with the game. In **Setup**, turn on **Lock screen calls, texts and driving directions**, save and allow notifications.
2. Enter a vehicle in the game. Close the in-game phone and leave the Android app on its **Tap to wake** screen. The driving panel appears above the standby buttons. Open a call prompt and the panel makes room for the call.
3. Set a waypoint on the game map. The arrow points straight to that waypoint, relative to the player's heading. The label below the distance says which way the pin lies. A pin across a river may point away from a bridge. Use the game map for the road route.
4. Change the pin to update guidance. Within 35 metres the panel shows **At waypoint** and hides the arrow. Removing the pin leaves the speed estimate available. Leaving the vehicle clears the panel. Disconnecting or losing fresh status clears guidance as well.

## How to read the numbers

**Est. km/h** measures horizontal distance between game positions divided by elapsed time on the host. We sample about every 450 ms. A dash means the estimate is unavailable. Zero means two recent observations reported no appreciable movement. Slow motion, pausing, sliding and sharp turns can differ from a dashboard in the game. This reading is independent of wheel speed. Changing the player, missing a position, a gap outside 250–1200 ms or an estimate above 120 m/s suppresses that reading. Hosts predating this field still supply waypoint guidance.

**Direct** uses straight-line distance. No road geometry, traffic, estimated arrival time or turn-by-turn route is supplied. The dashboard sends no commands to steer or move the vehicle.

Neither world coordinates nor the player handle are added to the handset packet. The current host sends the remaining lifetime of each reading, capped at three seconds. Legacy readings without that field expire on the handset after 3.5 seconds. Foreground rendering checks twice per second. The navigation notification uses the existing low-importance channel and omits speed.

## Verification

Run `bash scripts/check.sh` from the project root. To exercise a packaged Android build in a disposable Android 16 emulator, run the following after building and syncing the signed APK.

```sh
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/dashboard_emulator.py
```

The emulator uses a local relay with synthetic status. It exercises changes to the usable window, accessibility labels, waypoint replacement, arrival, leaving and re-entering a vehicle, a legacy host, and stale data. Its display sizes simulate narrow and wide windows. It cannot verify a physical hinge, game coordinates or the accuracy of a speed measurement.

## Local qualification on December 28, 2026

The signed Android 0.10.0 build (version code 17) came from the embedded relay APK. On an Android 16 AVD, the original 72 km/h and 1.6 km ahead-right reading stayed on screen through a 1080 × 2520 to 1968 × 2184 resize. The test replaced it with 18 km/h and a pin 256 m left, left the vehicle, rejected a reading with zero remaining lifetime, and entered again with a pin 120 m behind. At 2184 × 1080 it reported arrival and handled a legacy vehicle packet with no speed or pin. Stopping updates cleared the dashboard and navigation notification. These were synthetic packets. The first fixture attempt timed out on startup. The passing test explicitly waits for the initial connection and then closes the game phone.

Separately, we launched the packaged PengVIn Linux plugin and relay in a private game profile with a copied save. An authenticated WebSocket observer on loopback checked the status feed. We changed destinations on the game map and compared each label to the corresponding distance field divided by 1,609.344 and rounded to two decimal places.

| Game map | Host distance | Converted distance | Relative bearing |
| ---: | ---: | ---: | ---: |
| 0.32 mi | 518.81 m | 0.32 mi | 116.40° |
| 0.34 mi | 539.97 m | 0.34 mi | 26.35° |
| 0.35 mi | 569.13 m | 0.35 mi | 77.66° |
| 0.42 mi | 674.33 m | 0.42 mi | 109.95° |

The truck initially reported zero. While accelerating we saw an estimate of 7.77 m/s in a game-ready packet. Exiting removed the vehicle object. On re-entry the pin remained and speed settled to zero. During a later encounter the player left the vehicle and the game reloaded. We set the final two pins after the reload. During map selection the host could report a vehicle while the game phone was unavailable. Android requires a game-ready packet to display the panel. A fresh observer after returning to play received the final 674.33 m reading with the game ready. The game exited with code zero.

The distance comparison checks the map labels. We did not calibrate speed against an independent instrument or validate the bearing through a full set of turns. These separate tests leave end-to-end physical handset guidance, real folding, Vodka gameplay, overlapping prompts, miles and mph display options and road routing unverified or unfinished. For the streaming study on both runners see [presentation and recovery](flight-video.md).
