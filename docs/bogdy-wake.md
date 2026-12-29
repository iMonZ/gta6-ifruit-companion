# Opening Camera after wake on VISE

When the phone comes up, let the controls become available before tapping a tile. If you pressed early, lift your finger and tap again. A short wait matters even after the home screen appears. In the baseline on Bogdy a tap could highlight Camera without opening it, or open a different app.

**Follow-up** · The [selection-based wake checks](selection-wake.md) now let controls become available sooner. They also confirm that a conversation can open before any Camera tap. The measurements below describe the earlier fixed wait.

## What changed

The fixed-wait VISE plugin on Bogdy and stock Vodka keeps the preview live and makes the opening screen view-only. The minimum wait is 900 ms from the game first reporting a visible portrait. After that point two consecutive game ticks must report focus, readiness and an interactive phone. The timer is an empirical safeguard. The game does not acknowledge which tile it will activate.

The server rejects early button presses. A routed touch that begins during the wait stays rejected through release. A new screen ID retires the wait, and Stow remains available. Returning directly from Camera to an already visible phone does not restart the timer. The browser shows “Waiting for phone controls…” and Android uses the existing temporary view-only status. The timing change applies to the packaged VISE plugin. PengVIn and the legacy source kit do not start this timer.

## On-foot trials

We ran Bogdy VIctory AMD fac3da1a with VISE 0.9.8 under Proton Experimental on Linux, using a Radeon RX 7900 XTX, a private 1920 × 1080 desktop and no frame generation. Each plugin ran in a separate copy of the same profile with a warm shader cache. The local model was paused during gameplay. The title started in the parked truck. We checked the character was on foot before timing. In an earlier vehicle pilot the Camera tile showed a lock. This work does not make an unavailable camera usable.

The [desktop probe](../scripts/benchmark/README.md#first-tap-after-waking-on-foot) sent one routed down and up to the Camera tile after both touch readiness and a matching picture. Each sweep used 12 fresh connections with the same delay order. The stress test used a single connection until a timeout. We retained the failure, stowed the phone, and completed any remaining attempts on fresh connections. The probe waited 1.3 seconds after a successful open before requesting Exit. Both commands required a changed game status and the complete JPEG for that screen within six seconds. A second local viewer checked the return route independently.

| Minimum wait | Scheduled opens | Extra immediate opens | Notes |
| --- | ---: | ---: | --- |
| None, `b536599` | 4/12 | — | All eight taps with 0–150 ms extra delay missed. All four at 250 or 350 ms worked. |
| 350 ms | 12/12 | 8/10 | The initial sweep missed a problem. One repeat opened Reminders and another reached a message thread. |
| 600 ms | 12/12 | 9/10 | One repeat reached a message thread. The first scheduled Exit timed out with the viewfinder still streaming. |
| 900 ms | 11/12 | 20/20 | Trial 8 reached a message thread even with 250 ms added. All 31 successful opens also exited. |

Adding 300 ms at the client after the 600 ms guard had given 20/20 opens and exits, so we moved that delay into the plugin and ran the last row from a fresh launch. The sessions were sequential and sample counts differ. The repeated results support waiting before accepting a tap. They do not establish that 900 ms is optimal.

**The remaining miss matters.** On all three guarded wakes where the first waiting status arrived within 100 ms of the unlock request, the test ended on a message thread. On the 900 ms build that status arrived after 64 ms and the tap went out after 1,249 ms. We only captured the resulting page on these failures. We cannot tell whether the game had already opened a conversation before the tap. A phone route identifies the portrait stream, not a particular grid or page. Avoid sending a blind retry. Check the displayed page first.

### Cost of waiting

With the final 20 immediate repeats, the median first picture arrived 275 ms after unlock, controls became available at 1,076 ms and the median gap between picture and controls was 798 ms. Once sent, the Camera command took a median 229 ms to receive its matching JPEG and Exit took 185 ms. These measurements end on the desktop before handset decode. The extra wait is visible on each wake.

### Recheck the counts

Run `python3 scripts/benchmark/wake_report.py docs/bogdy-wake.csv` from the repository root. In the [attempts](bogdy-wake.csv), the first 12 rows per build are the scheduled sweep. The remaining rows are immediate or delayed follow-ups. New connections after a failure have their own entries. The baseline had no separate readiness timestamps in its log. All wake times are microseconds from unlock and response times are relative to each command. A blank response means the transition was not measured. Medians for each command include only completed transitions.

The primary client checked the presence of the Camera timing marker independently of its value. The first marked timestamp in a process can be zero. For rows flagged `zero_first`, we used the observer's first matching receipt and separately confirmed a positive timestamp in the next frame on that route. No clocks were combined across devices.

The VISE plugin SHA-256 prefixes in test order were `fc59413c08d361a6`, `243567b964302868`, `055c894ac7d83188` and `c7473e3dcf101a74`. All four sessions reported 4,151 shader hits and no misses.

## Fold7 over router Wi-Fi

We paired the isolated Fold7 preview with the final plugin using the embedded relay and a private Wi-Fi address. The authenticated Android channel used port 53317. There was no ADB forwarding or reverse forwarding. Wireless ADB injected touches and read the app log. It shares the radio with the test. The temporary instrumented APK had SHA-256 `08c7208d54a752bc90a3f40434d8d46b0fa3276879ff2a61b7167ee35824554f`.

For each open the script waited for the host to report touch readiness and for Android to commit the matching portrait. It also compared the app icon area on the desktop feed with a known home grid before sending a tap. These checks add time. The first ten pairs had no intentional extra wait. The second ten added 900 ms before tapping Camera. **All 20 opens and all 20 exits completed.** A separate viewer confirmed every response route. The 40 sets of events and 20 subsequent stows matched the Android log.

| Android time from injected touch-down, ms | Open Camera | Exit to portrait |
| --- | ---: | ---: |
| Median changed status | 206 | 168 |
| Median decode complete | 249 | 215 |
| Median first draw | 254.5 | 221 |
| Median frame commit | 263.5 | 223.5 |
| 95th percentile commit | 283 | 292 |
| Maximum commit | 283 | 296 |

Median commit for the two sets was 260.5 and 267.5 ms for opens, 215 and 225.5 ms for exits. A commit callback precedes physical display scanout. This is an app response measurement after the screen is ready. It excludes the wait to wake the phone and the trip through ADB before Android issued the event. See the [relative event traces](bogdy-wake-traces.json) and [summary](bogdy-wake-summary.csv). Recompute with `python3 scripts/benchmark/control_response.py docs/bogdy-wake-traces.json /tmp/wake-events.csv /tmp/wake-summary.csv`.

The preview was removed. Companion package paths and movie lists on both phones matched the preflight checks. The copied Bogdy installations rolled back to the previous plugin and all 108 original save hashes matched. This test covered a stationary game camera, warm startup and the 1080 × 2520 Fold7 display. REDMAGIC was locked. Moving camera footage, native Windows, physical finger-to-display latency and cold startup remain unverified for this change.

## Stock Vodka

We repeated the desktop test with the same packaged plugin on stock Vodka, VISE 0.9.8, Proton Experimental and an isolated copy of the profile. The executable had SHA-256 `15df4824b8451fc75212da390316c91529d7ffc4aea17f96cdf0367e9f4b7ccb`. Both runners rejected an early HTTP press and Select during wake, ignored a continued press through lift and stayed on the same portrait. The stock test then completed [12 scheduled and 10 immediate open/exit pairs](vodka-wake.csv). A local sample from before each of the 22 taps showed the home grid.

On the ten immediate repeats, the first picture arrived at a median 331 ms and controls became available at 1,099 ms after unlock. Median tap to matching desktop JPEG was 266 ms on open and 220 ms on Exit. We verified both plugin copies, configuration, test saves and 108 original save hashes after restoring the profile. The local model service passed its health check after restart. This stock check used a local client. The Fold7 numbers above are for Bogdy only.
