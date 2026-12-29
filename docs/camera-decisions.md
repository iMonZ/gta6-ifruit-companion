# Why pictures were missing during Camera Pro recordings

**The packaged relays applied the shared target on all eight secure subscriptions.** In 61 of 63 recorded gaps over 250 ms, the relay selected no intermediate picture for that phone. The desktop observer still saw pictures in every gap. The phones could not have recovered most of those missing pictures by changing their recording queues alone.

For a take you want to keep, use a single viewer first. If two people need to record, [try the optional shared target](camera-pro.md#two-phones-on-the-same-wi-fi) and check both clips. The default remains per viewer. This trial measured where frames went during stalls. See the [earlier comparison](camera-share-live.md) for a test with sharing on and off.

## What happened between recorded frames

Each count below describes a desktop picture strictly between two consecutive saved frames more than 250 ms apart. Counts are per recording. The same publication can appear once for each phone.

| Game | Long gaps | Intermediate pictures | Skipped by pacing | Replaced in queue | Discarded as stale | Selected for delivery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | 27 | 283 | 31 | 236 | 14 | 2 |
| Vodka | 36 | 538 | 287 | 223 | 28 | 0 |
| Total | 63 | 821 | 318 | 459 | 42 | 2 |

- **Pacing** skips an input that arrives ahead of the next admission time after congestion. The trace counts how often sharing was active per subscription. It cannot distinguish which specific pacing skips would also have occurred with ordinary per-viewer pacing.
- **Replacement** happens when a newer picture takes the place of a queued one. A pending socket write can prevent the writer from keeping up. This was the most frequent outcome on PengVIn.
- **Stale** pictures waited at least 32 ms and had a newer picture queued when the writer checked.
- **Selected** pictures reached the HTTP writer. Selection does not establish network delivery or successful display. Two such pictures fell inside separate PengVIn holds. The trace does not explain why those two missed the recording.

Every intermediate picture matched a decision in its phone’s trace. Across the complete connections, including warmup, PengVIn recorded 64 socket writes lasting at least 80 ms and Vodka recorded 115. The longest were 811 ms and 684 ms respectively. Slow writes can reflect several delays, including the receiver, network and OS buffers. We have no per-write timestamps tying individual stalls to a specific cause. These results do not establish radio loss, a game-thread freeze or a performance win from changing the queue size.

## Recording checks

| Game | Phone | Saved frames | Long gaps | Worst gap | Shared input evaluations |
| --- | --- | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 891 | 15 | 810 ms | 1,204 |
| PengVIn | REDMAGIC | 902 | 12 | 598 ms | 1,205 |
| Vodka | Fold7 | 618 | 20 | 474 ms | 2,373 |
| Vodka | REDMAGIC | 616 | 16 | 631 ms | 2,373 |

Each row combines two recordings of about 22 seconds. Shared input counts include skipped frames and time before and after recording. There were no evictions. Each phone queue matched exactly one report by its selected publication timestamps, independently of which phone disconnected first. The desktop report contained neither phone labels nor recording contents.

We reused the [isolated profiles and recorded motion](camera-embedded.md#how-we-checked-the-packages). The Fold7 and REDMAGIC took turns driving the live camera on each runner. The other device recorded with zero movement commands. Both used router Wi-Fi and secure Android pairing, with no ADB forwarding. PengVIn ran on Linux, and stock Vodka with VISE 0.9.8 ran under Proton Experimental. The Android app was the separate instrumentation preview. Native Windows, the signed phone build and live sensor response were outside this run.

The transferred hashes matched. FFmpeg decoded all 3,027 frames, including eight opening previews. The other 3,019 frames matched the desktop timeline. The largest MP4 timestamp discrepancy was 100 µs, exactly the allowed limit. No queue overflow was reported. All 63 gaps had two valid timed endpoints. These are recording measurements for the game-to-phone camera path. Android tile mirroring runs in the opposite direction.

## Diagnostic access and packaging

Set `IFRUIT_CAMERA_TRACE=1` before starting the game for a [local report after disconnect](../scripts/benchmark/README.md#diagnose-camera-recording-gaps-in-a-packaged-game). It’s off by default. Neither game required access to the launcher’s stderr. The LAN listener returned 404 and desktop requests without setup headers returned 403 on both runners. The Linux package also returned 404 on the authenticated Android listener and on the desktop when tracing was off.

With slow loopback HTTPS readers, sharing stayed inactive at the default, for one viewer with sharing enabled, and with pacing disabled. Two slow readers with sharing enabled produced positive counts on both. Tracing off yielded neither reports nor stream log lines.

Two local package builds matched across all nine artifacts. SHA-256 prefixes were `8cc17a7b8271d639` for the PengVIn archive, `a9d8f07dd44634ee` for the Linux relay and `82e1f1a70fd982d3` for the VISE ZIP. We verified the managed executable or mapped ASI against the corresponding package. Both profiles were restored and 108 live save hashes matched. The temporary phone installations and copies of the test clips were removed. The original package paths and movie lists matched after cleanup.

[Per-clip results](camera-decisions.csv) · [Relative traces](camera-decisions.json.gz) · [Analyzer](../scripts/benchmark/camera_decisions.py)
