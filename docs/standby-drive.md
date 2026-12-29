# Driving without background alerts · build 42

[Set up the dashboard](driving.md) · [Test the signed app](../android/tests/dashboard_emulator.py)

A player who declines notifications can still see vehicle speed, turns and the remaining distance while iFruit is open. **Driving dashboard on standby** defaults to on. It does not grant notification access, enable background alerts or change the follow setting.

## How the connection works

PengVIn and the Vodka VISE plugin advertise `drive_dashboard` with authenticated WebSocket status, including when the player is on foot. Android can retain the connection as it puts the game phone away, then display a reading when the player enters a car. This matters on Vodka, which does not advertise PengVIn's standby message extension.

With the dashboard enabled, the foreground listener takes readings directly from the current socket. A fresh vehicle reading can outlive a temporary loss of in-game phone controls. Each reading expires according to its remaining lifetime, less the measured delivery delay. Leaving a vehicle, losing the socket or leaving standby clears the reading. A missed update cannot extend its deadline. Calls and timed prompts still take priority over the panel.

When the user has enabled background alerts, the service maintains its own subscription for notifications. An older host without foreground standby support can still supply the panel through that service. A periodic service refresh cannot override an active foreground subscription.

## Android 16 checks

The signed app came from a local native relay in a disposable emulator. In the `--foreground` case the test denied notification access, checked that background alerts were off and verified that no notification or handset service appeared.

- A Vodka-style host started on foot. After entering a vehicle, the test switched units, opened and closed the emulated foldable, and kept a right turn in 0.31 mi at 45 mph. The same subscription covered the transition to standby.
- A silent connection expired the reading. Breaking the socket cleared the next one. Reconnecting showed a different turn, and leaving the vehicle cleared it. No game input or additional video request accompanied these changes.
- Going Home closed the subscription. Returning to iFruit restored the route on standby. With the dashboard disabled, a PengVIn-style host could still deliver a message without displaying the route.
- With notifications enabled, the foldable test retained units and guidance through three posture changes. At 200% text size the separate layout test checked narrow, wide, short and simulated cutout windows. An incoming call replaced the panel and clearing it restored the route.

The emulator's posture and display size are controlled separately. These tests do not exercise Samsung's physical hinge or a real lock-screen transition on a folding phone.

## Physical phones over Wi-Fi

The Fold7 cover used 1080 × 2520 at 420 dpi. REDMAGIC used 1116 × 2480 at 460 dpi. Separate Android preview installations left the existing packages in place. Both reported notification permission denied. The packaged relay used pinned Android pairing over the router WLAN. ADB handled setup and inspection with empty forwarding and reverse lists.

### Controlled replay

A disposable host sent selected readings from the [PengVIn](drive-26-pg.csv.gz) and [Vodka](drive-26-vod.csv.gz) driving traces. These are individual readings, held long enough to inspect both screens. The first host profile omitted the standby message extension. The second enabled it.

| Input | Observed on both phones |
| --- | --- |
| Vodka at 108,964 ms | 48 km/h, U-turn in 813 m, 932 m remaining |
| PengVIn at 368,168 ms | 53 km/h, right in 99 m, 415 m remaining |
| Direct bearing with no road | Ahead left, 115 m |
| Empty, expired or out of vehicle | No panel |
| Stop sending for four seconds, then change the route and resume | Old panel disappeared. Keep left in 140 m appeared. |

![Fold7 cover, right turn in 99 m](images/drive-42-pg-cover.png)

![REDMAGIC, U-turn in 813 m](images/drive-42-vod-redmagic.png)

The UI check compared visible controls with Android accessibility labels and checked button bounds and label pixels. Both previews had one established connection each while on standby, with no handset service or notification.

### Live driving on both runners

Each private game used a copy of the same truck save, the packaged plugin and the Linux relay. Both phones connected at once using separate preview packages built from the same Android sources as the signed APK. The Fold7 used wireless ADB for inspection and REDMAGIC used USB. Each phone reached the desktop over Wi-Fi without ADB forwarding. We saw one established relay connection per handset on standby. Notification permission stayed denied and the background handset service was absent at each accessibility check.

1. With the game phone stowed, both dashboards showed **0 km/h · Set a waypoint**. We chose the same destination in each game map. Both handsets showed **Turn left in 435 m · 1.3 km remaining**. On Vodka the old reading expired while the map was open. The turn appeared after closing the menu.
2. We accelerated, then reversed. Both handsets followed the updated guidance. The table below links the live dashboard crops during reverse. Times are milliseconds since the start of the corresponding desktop trace.
3. When the driver got out, both panels cleared. Re-entering the truck restored the left turn in 435 m on PengVIn and **Keep right in 784 m** on Vodka. With these key bindings, E exited the truck on PengVIn. E left the driver in the vehicle on Vodka and F worked. The log retains the first attempt separately.

| Game | Fold7 cover capture | REDMAGIC capture | Matching host poll | Both screens |
| --- | --- | --- | --- | --- |
| PengVIn | [189408–189704](images/drive-42-live-pg-cover.png) | [189372–189705](images/drive-42-live-pg-redmagic.png) | 189590 · 8.258 m/s, keep right in 784.28 m | 30 km/h, keep right in 784 m, 2.0 km remaining |
| Vodka | [143127–143397](images/drive-42-live-vod-cover.png) | [143107–143469](images/drive-42-live-vod-redmagic.png) | 143220 · 7.683 m/s, left in 369.56 m | 28 km/h, left in 370 m, 1.2 km remaining |

All 26 [Android accessibility observations](drive-42-screens.csv), including empty panels, matched at least one status poll within the request window in the [PengVIn](drive-42-pg.csv.gz) or [Vodka](drive-42-vod.csv.gz) trace. Each log uses its own monotonic clock origin. The observer waited 180 ms between polls and marked the midpoint of each request. The vehicle flag describes the presence of a fresh vehicle reading. A paused game can lose that reading while the player is still seated.

Accessibility dumps can wait for the screen to settle. The two acceleration checks per runner labelled `pulling` returned after the truck stopped. We used the four shorter screenshot windows above to check motion. These observations verify agreement with the plugin at sampled times. They cannot measure display latency, calibrate vehicle speed or establish the accuracy of an entire route.

After testing we removed the preview apps, checked the installed package paths and versions, restored the private test files and compared the 108 live save files with their original hashes. The signed APK was tested in the emulator. Physical testing used the Fold7 cover and the REDMAGIC portrait display. [Later in-game tests](vehicle-switch.md) covered changing to a different vehicle. [Build 48](drive-fold.md) later covered a physical display handoff with controlled guidance.
