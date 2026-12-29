# iFruit Companion 0.9.0 for stock Vodka

Use the in-game phone on Android or in a browser. The game stays in third person while you use the phone. Camera opens its own viewfinder.

## Setup

1. Close the game. Use the stock Windows x64 `vodka.exe` with SDL3 gamepad support, retail Series X 1.0.2.1 and VISE 0.9.8 or newer. The tested runner is Vodka 0.9.0-rc.2. Keep the normal runner and saves.
2. If upgrading, disable FruitBowl's companion, Phone2D and other phone camera plugins, including the old `ifruit-thirdperson.asi` and `ifruit_companion_helper.luau`. FruitBowl uses the same ASI filename. Back up manual installations outside the active plugin folder first. Stop old companion relays. Set `VODKA_IFRUIT=0` in the old launcher or select the stock runner in place of any old launch wrapper.
3. Install the VISE ZIP with the manager or copy only `plugins/ifruit-companion.asi` to VISE's plugins directory. Start Vodka. The ASI runs its own relay in the game process.
4. Open [desktop setup](http://127.0.0.1:18767/) on your PC if it does not open automatically. Select a trusted private address. Choose **Pair a browser** for web access or **Install Android app** to download the included signed Android 0.9.0 app. Install the signed update over the previous app to retain your pairing. Confirm the address. Return focus to the game.
5. In Story Mode, wait until the game allows phone use. Tap to wake, drag to scroll, swipe from the edge to go back and use the bottom handle for controls. Use Camera for aiming, zoom, light, selfie and shutter. Wait for the photo to finish saving before you press Back.

Web pairing codes expire after five minutes and work once. The desktop setup listener uses loopback port 18767, the game API uses loopback 8769 and the phone connects on TCP 8768. HTTP is unencrypted. Only use trusted networks. Do not forward those ports or share the QR or credentials. The optional settings `IFRUIT_ADDRESS`, `IFRUIT_NO_BROWSER=1`, `IFRUIT_AUTO_RELAY=0`, `LARP_PHONE_PORT` and `LARP_PHONE_FPS` are supported.

## Share Android with the in-game phone

1. Install the 0.9.0 Android app and the matching desktop build. Open **Android** on the in-game phone. The tile needs PengVIn's phone app API (ABI 1.7 or later) or stock Vodka with the VISE GameUI plugin. The legacy Vodka source kit and browser client can still view the game phone.
2. Press **Select** again on the controller or keyboard. Scan the QR with a scanner that can open `ifruit://` links. Check the PC address and tap **Pair this phone**. The QR works once for 60 seconds. Alternatively use **Pair Android securely** on the PC setup page. Existing web pairings use a separate code.
3. Keep **Android** open in-game. Tap **Share to game** in the app. Allow notifications for the Stop action. Choose one app in Android's sharing prompt when available. Earlier Android versions may offer only the entire display, including notifications. The in-game display is visible to anyone watching or recording the game.
4. Control the app on Android. Press **Back** in the game or tap **Stop** in Android's notification to end sharing. Locking the phone, hiding a shared app, or losing the connection also ends it. A dropped connection can leave the last frame on the tile for up to three seconds. Each session requires fresh Android consent and ends after 30 minutes.

The desktop relay listens on the selected private IPv4 address. The default Android port is **9768** for TCP and optional UDP. Choose **Android connection help** in desktop setup to change it. Allow it only on the trusted network. The QR binds the connection to the relay certificate. If the certificate or address changes, request a fresh QR. The legacy web installation page and HTTP relay remain available for compatibility. They cannot start screen sharing.

## Optional presentation limit on Proton

Leave the default in place for normal play. To try a shorter queue, close Vodka and set `LARP_PRESENT_MAX_INFLIGHT=1` and `VKD3D_SWAPCHAIN_LATENCY_FRAMES=2` for a single launch. In a Steam shortcut that starts the game directly, use `LARP_PRESENT_MAX_INFLIGHT=1 VKD3D_SWAPCHAIN_LATENCY_FRAMES=2 %command%`. If using the project's Linux reference wrapper, run `Play-Vodka.sh --stock --one-present` instead. The wrapper is separate from the plugin.

These settings affect the whole game and may reduce performance. The runner must support the presentation limit. The Proton setting requires compatible vkd3d-proton support. The plugin leaves both settings alone. Remove the options and restart to restore your previous behavior.

## Troubleshooting and removal

Check `vise.log` for “Positional touch ready”, “iFruit 0.9.0 ready” and “iFruit virtual gamepad ready”. If no gamepad is available, enable SDL3 in Vodka. If the game cannot open the phone, check focus, menu and cutscene state. Check for another app using those ports if pairing is unavailable. Restart the game after changing plugins. Hot reload is unsupported.

Exit the game before disabling or removing this plugin in the manager. For a manual install remove just the ASI. Saved pairing data remains under `%LOCALAPPDATA%\larp\ifruit_companion.json` and its `.paired` and `.address` files. Keep these for upgrades. Removing them resets pairing for every Vodka companion using that configuration.

[Project and source](https://github.com/iggut/gta6-ifruit-companion) · [Build instructions](https://github.com/iggut/gta6-ifruit-companion/tree/main/vodka/asi)

## Optional Android handset mode

Open **Setup**, enable **Lock screen calls, texts and driving directions**, save the pairing and allow notifications. Use the current header-authenticated pairing. Legacy query mode keeps its existing foreground controls. The connected-device notification keeps a status connection open while you switch apps or lock the screen. It never opens the in-game phone or requests a video stream. Tap **Stop** to turn off background alerts. Removing the task also stops the service until you reopen the app.

**Incoming calls can light the display and show the in-game caller and picture over the lock screen.** The phone stays locked. If Setup shows **Allow full-screen game calls**, tap it and enable full-screen alerts for iFruit in Android. Leave that access off to use notification cards only. Do Not Disturb, channel importance and device settings can suppress interruptions. When you are already using your phone, Android can show a heads-up card instead.

The call screen closes when the call ends, times out or disconnects. **Silence** stops a game ringtone on this device. For a supported incoming PhoneComms call, use **Answer** or **Decline**. These controls only affect the game. Message cards are private Android notifications and follow the device’s lock-screen privacy settings.

- **Game calls** use the call screen, the caller's texture ID and the player's observed ringtone. Use the game to answer a story call. Missing media falls back to a text card and the companion's built-in effect.
- **PhoneComms on PengVIn** offers Answer, Decline, Hang up or Cancel while the host confirms a supported call. Scripts can supply a hexadecimal game texture ID in the contact avatar field. A standard incoming script call uses game ringtone 1. Arbitrary script audio paths stay on the PC.
- **Messages** appear while the app is in the background. The native reader skips existing unread history and only forwards supported text labels. The in-app previews and timed responses remain available.
- **Driving** shows a prompt to set a waypoint, then an arrow and straight-line distance relative to the player heading. Set the waypoint on the game map. The card clears on exit or loss of status.
- **Camera** uses adaptive gyro smoothing by default. Tap the camera gear to adjust sensitivity. Clear **Stabilize gyro camera** in Setup for the original response. Touch panning remains available.

The plugin reads the player's installed game assets on demand. It supports the retail 1.0.2.1 layouts. If automatic discovery fails, set the launcher environment variable `IFRUIT_GAME_DIR` to the directory containing `audio.rpf` and `data/ttdb/ui/ttdb_ui.ttpf` before starting the game. Only the authenticated current call can request its image or tone. Game art and audio stay out of the packages.
