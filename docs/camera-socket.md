# Where Camera Pro waits on Wi-Fi

**Both phones spent nearly all of each long preview pause waiting in the secure stream reader.** Data usually continued to arrive slowly. For a recording you want to keep, enable [Also save a copy from the PC](camera-pro.md#save-a-second-video-from-the-pc). This study leaves the shipping settings unchanged.

We replayed a moving Vodka camera sequence through the packaged Linux relay to one phone at a time over router Wi-Fi. Each phone recorded four takes of about 22 seconds. This checks the game-to-phone path from a fixed input. The [earlier live trials](camera-pack.md) cover both games. Android screen sharing in the other direction uses a different transport.

## Where the time went

A pause here means more than 250 ms between **completed JPEG reads** entirely inside the recording window. We measured time in TLS input calls, including waits for bytes, before handing pictures to the decoder. We also sampled the raw socket during the longest individual input call in each pause.

| Measurement | Fold7 | REDMAGIC 9 Pro |
| --- | ---: | ---: |
| Preview pauses | 58 | 79 |
| Source pictures at most 100 ms apart | 57 | 76 |
| Smallest share of a pause inside TLS reads | 99.47% | 98.08% |
| Largest share spent on reader CPU inside those calls | 0.96% | 2.60% |
| Raw socket samples with readable bytes | 17 / 3,021 | 79 / 3,790 |
| Pauses with enough desktop observations | 57 | 79 |
| Acknowledged byte count increased | 56 / 57 | 78 / 79 |
| Bytes outstanding at every observation | 55 / 57 | 78 / 79 |
| Retransmitted byte count increased | 3 / 57 | 1 / 79 |
| Median upper estimate of acknowledgement rate during wait | 365 kbit/s | 462 kbit/s |
| Range across full recordings | 3,769–3,979 kbit/s | 3,237–3,722 kbit/s |

During 132 of 136 measurable waits, the desktop saw acknowledgement progress, outstanding data at every sample and no increase in retransmitted bytes. In the last three takes per phone we also collected TCP window sizes. In 97 of 106 measurable waits, both the advertised receive window and the congestion window had room at every observation. A full receive window is unlikely to explain most of these delays.

The slowest JPEG interval reached 670 ms. The desktop control's longest interval was 74.31 ms. In 123 of the 137 pauses the longest input call returned 16,384 plaintext bytes. A TLS reader can consume partial input while it waits for more bytes. An empty raw socket sample does not mean no packets arrived. Shorter TLS records would still need to deliver the full JPEG before it can be displayed.

These measurements point to slow delivery during the read. They cannot identify which Wi-Fi hop, router queue, driver or scheduling delay caused it. They give little reason to spend more CPU decoding or to enlarge the Android recording queue. A wired desktop control would help distinguish the two wireless hops when available.

## What was saved

All eight phone files matched the transferred hashes, decoded completely as silent 512 × 512 H.264 and contained changing images. No recording queue overflowed. The Fold7 files contained 1,686 frames with 18 gaps over 250 ms. REDMAGIC saved 1,558 frames with 26 such gaps. File timestamps represent source timing. A burst can bring several pictures after a long wait, so preview pauses and movie gaps need separate counts.

The [clip measurements](camera-socket-clips.csv) include duration, changed thumbnail pairs, decoder handoffs and estimated picture age at handoff sampled every 10 ms. Time holding a picture older than 250 ms ranged from 16.09% to 17.48% on Fold7 and from 22.29% to 38.64% on REDMAGIC. These ages do not include display scanout.

## Reproduction and uncertainty

- The fixture looped 300 original Vodka JPEGs at 44 Hz with scheduled desktop timestamps. Build 57 used its default pacing, packing disabled and a fresh paired stream per take. The diagnostic APK used a separate package and key. ADB was wireless on Fold7 and USB on REDMAGIC. No ADB forward or reverse mapping carried video.
- The probe waited 120 ms before the first TLS read. All eight connections showed queued bytes during this control. A separate thread checked available bytes about every 5 ms without consuming any. The largest conservative observation gap within the analyzed reads was 15.03 ms. The observer and tracing could affect timing.
- Four handset uptime probes before and four after each recording bound the difference between clocks. The analysis allows 10 ms uptime quantization and 5 ms extra margin on each side. The resulting uncertainty intervals were 40–51 ms wide. Only desktop observations wholly inside the longest read for every allowed offset count. We required at least three samples, at least 50 ms between the first sample's end and last sample's start, and no observation hole over 75 ms. Blank TCP values mean insufficient evidence.
- The acknowledgement rate divides the byte increase by the shortest possible sample separation. Widening both clock margins by another 20 ms left 124 of 126 measurable waits with acknowledgement progress. The median upper rate estimate changed from 434 to 419 kbit/s.
- [Reproduction commands](../scripts/benchmark/README.md#camera-socket-timing) · [Timing archive](camera-socket.json.gz) · [Individual pauses](camera-socket.csv)
