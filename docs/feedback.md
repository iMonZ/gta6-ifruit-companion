# Sharing startup and long feedback waits

The [in-game follow-up](startup.md) checks how the first accepted picture relates to what appeared on the desktop in PengVIn and Vodka.

## What changes in build 40

When motion begins, the phone prepares the hardware encoder and negotiates the video transport. During setup the worker can hold the initiating picture past the relay's 100 ms freshness allowance. If preparation takes at least 66 ms, the worker now keeps the encoder ready and returns to capture. The next changed picture starts the video with an independent keyframe. If the screen has settled, a 66 ms deadline makes a final JPEG eligible at the next check. Subsequent video uses the usual 400 ms idle threshold.

This preserves the timestamp of the picture actually captured. No deadline was relaxed and no existing image was given a new timestamp. Setup itself can still take time, and the first submitted keyframe can still arrive too late.

After the share, **Share to game → Last stream** keeps the recent median and p95 for each transport. The new **Session** line reports the maximum feedback wait and the number over 250 ms across all timed acceptances on that transport. A request for a new keyframe is a separate outcome. A lost reply or an unresolved upload when sharing ends has no known duration. The totals exclude both.

## What the clocks measure

The [previous powered trial](stream-report.md#battery-report-in-build-39) reported 410 ms p95 on REDMAGIC. The receiver's longest gap was 314 ms. The two numbers measure different things.

1. The phone records a send just before fragmenting an encoded picture. It records acceptance after reading an authenticated reply for the same sequence.
2. The relay records a completed picture, checks its freshness and dependencies, and either requests a refresh or sends it to the receiver. It records the reply just after handing it to the socket.
3. The receiver timestamps each nonempty request. The interval between consecutive accepted pictures is a delivery gap. A long wait for a response can coexist with regular arrivals.

The [loopback transport check](../android/tests/transport/TransportTest.java) sends a valid duplicate reply, then waits 410 ms before polling. Exactly one acceptance over 250 ms appears even though the peer already replied. This demonstrates why waiting to poll matters. It cannot attribute the previous Wi-Fi result.

## Moving-camera comparison

Both physical handsets replayed the same 25 fps [Parkrun footage](camera-latency.md) in a test app. A separate instrumented companion preview captured just this app, using Auto and hardware H.264. Both handsets stayed externally powered. The desktop and both phones used router Wi-Fi. REDMAGIC used USB instrumentation, Fold7 used buffered wireless ADB. The tests checked the WLAN routes, established TLS sockets and empty ADB forward and reverse lists.

The desktop ran the native Linux relay with timing probes and a local HTTP receiver in place of the game. The receiver accepted encoded pictures without decoding them. This isolates the delivery path. The measurements exclude gameplay, display scanout and handset energy. The phone buffered event numbers and timestamps locally. Desktop events were written to RAM. The test instrumentation is absent from the distributed APK.

The timing previews preceded the separate [upgrade correction](compatibility.md#android-reconnect-after-an-update--build-40). The signed package was checked separately for upgrade behavior. Its timing was not measured.

Each phone ran two control shares before the two candidate shares. In order the control runs were REDMAGIC, Fold7, REDMAGIC and Fold7. The candidate reversed that order. One Fold7 share per build used a shorter observation period. Compare rates or matching durations when interpreting counts.

[Numeric traces](feedback-40.json.gz) · [Summary CSV](feedback-40.csv) · [Analysis instructions](../scripts/benchmark/README.md#udp-feedback-and-the-first-keyframe)

The first picture's extra preparation time is capture-to-send time minus the fastest such time in that share. The transition runs from the final JPEG delivered to the receiver to its first accepted AVC picture. All intervals are in milliseconds.

| Handset and build | Run | First extra | First accepted sequence | Transition | Video accepted / sent | Feedback p95 | Feedback max | Receiver max gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 39 | 1 | 90.6 | 1 | 118 | 1680 / 1680 | 35.9 | 145.3 | 70 |
| Fold7 39 | 2 | 54.1 | 1 | 82 | 1031 / 1031 | 38.4 | 46.5 | 58 |
| Fold7 40 | 1 | 16.4 | 1 | 114 | 1029 / 1029 | 34.1 | 56.5 | 65 |
| Fold7 40 | 2 | 54.1 | 1 | 79 | 1679 / 1679 | 35.9 | 49.4 | 61 |
| REDMAGIC 39 | 1 | 207.9 | 3 | 300 | 1671 / 1673 | 61.4 | 146.4 | 122 |
| REDMAGIC 39 | 2 | 137.7 | 3 | 247 | 1676 / 1678 | 61.4 | 68.6 | 83 |
| REDMAGIC 40 | 1 | 42.0 | 1 | 236 | 1673 / 1673 | 60.7 | 101.0 | 116 |
| REDMAGIC 40 | 2 | 56.2 | 1 | 181 | 1676 / 1676 | 62.2 | 75.0 | 81 |

The REDMAGIC control showed two refresh replies per start. In both runs the first picture was already more than 100 ms behind the fastest phone-side preparation time before transmission. The two consecutive 205 replies are consistent with rejecting an old picture and waiting for an independent keyframe. The traces do not identify the rejection reason directly. Build 40 delivered all 3,349 REDMAGIC pictures. Both builds delivered every Fold7 picture. Two starts per handset and build are insufficient to estimate the effect across varying Wi-Fi conditions. Steady-state REDMAGIC feedback p95 remained around 61 ms.

### Investigating the long waits

The relay assembled 12,119 pictures and accepted 12,115. The phone read 12,107 acceptances. Each run ended with a final acceptance outstanding. No matched acceptance exceeded 250 ms. The largest relay interval between assembly and reply was 2.148 ms. The earlier 410 ms p95 did not recur.

To localize variation, subtract each stage's fastest observed interval within the same burst. A constant clock offset cancels. Clock drift, scheduling, buffering and the act of measuring can still affect the result. The differences below are extra time above a local minimum. They cannot measure absolute one-way radio delay.

- REDMAGIC control 1, picture 949, took 146.4 ms. The send-to-assembly interval was 4.4 ms above its minimum. The relay took 1.1 ms. The interval from relay reply to phone read was 136.0 ms above its minimum. The preceding poll began 49.3 ms before that read. Waiting a single poll interval does not explain the entire delay.
- Fold7 control 1, picture 839, also showed a long reply-to-read interval, 131.4 ms above its minimum.
- REDMAGIC build 40 run 1, picture 1125, took 101.0 ms. The send-to-assembly interval was 79.1 ms above its minimum while the relay took 0.2 ms. Delays can occur in either direction. The measurements cannot isolate a handset driver, radio or access point.

Video p95 covers the most recent 256 timed acceptances. Maxima cover the entire burst. The timing markers slightly precede the app's measurements. The joins check picture lengths, reply status and accepted payload sizes. These observations explain why a receiver gap, an acceptance delay and an in-game frame age must be reported separately.
