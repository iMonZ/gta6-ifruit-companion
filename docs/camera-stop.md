# Camera Pro · Recovering the end of a PC copy

Build 38 lets the optional PC copy include game pictures the relay had already received when the user pressed Stop but the phone had yet to receive. Install both the Android app and native relay for this improvement. Keep both files until you have reviewed the results. [Setup and limits](camera-pro.md#save-a-second-video-from-the-pc)

## How it works

In [build 37](camera-start.md), a 54.319-second PengVIn recording on REDMAGIC had its last picture at 53.276 seconds. The copy also ended early because Android used the last publication it had received as a hard upper bound.

The recorder now keeps up to 128 pairs of timestamps, about 2 KiB of timing data. On manual Stop it chooses a recent picture from the recording with the smallest apparent delivery delay. The phone supplies its publication timestamp and the interval between receipt and Stop, less one frame period (33,333 µs). Waiting for the original MP4 to save cannot lengthen that interval.

The PC observed the selected picture before the handset received it. Adding the remaining interval to the PC's observation time gives an intentionally early estimate of Stop on the PC clock. If the buffer dropped that picture, the relay uses the nearest preceding picture it kept. It checks **both** the publication timestamp and its own observation time before returning any later pictures. This approach assumes the monotonic clocks run at comparable rates. It needs no shared wall clock.

- The relay keeps the existing 24 MiB picture budget and negotiated 30- or 60-second span. The new request fields are optional. A build 37 phone or relay keeps its earlier behavior.
- A missing, stale or discontinuous clock disables the extension. Android considers only observations within 3.5 seconds of Stop. If the relay has no matching or earlier observation, it uses the old endpoint.
- Only real pictures from the same camera recording are eligible. The original video, live delivery path and draft recovery are unchanged. The copy must still cover at least 90% of the originally requested interval. Later pictures cannot compensate for missing coverage.
- The copy can still start late or end early. This cannot recover a missing game publication, a lost camera route, a disconnected viewer or an expired buffer.

## Repeatable checks

Run `bash scripts/check.sh` for the Android transport suite and Go race tests. They exercise delayed bursts, sampling, obsolete timing history, gaps, older clients, fallback, out-of-range pictures, clock changes and recording limits. To simulate an interrupted ending in a disposable Android emulator, run the following from the repository root with the Android SDK and packaged APK available.

```bash
IFRUIT_TEST_BUNDLED_APK=1 python3 android/tests/source_copy_emulator.py --tail
```

The harness uses ADB reverse only on its emulator. Its temporary Go overlay withholds live delivery after the relay has observed each game picture. The release relay contains no artificial delay. In a 1.2-second interruption, the signed build returned 49 frames spanning 3.84 seconds. The original had 35 frames spanning 2.702 seconds. A separate recording interrupted by leaving the camera saved 21 frames. All three decoded with 12 moving marker positions.

## Controlled physical replay

The same test relay served both phones simultaneously over router Wi-Fi. We alternated a loop of 500 Vodka pictures, 50 PengVIn pictures and the Vodka loop again. All used 33,333 µs publication spacing. Each handset issued Record, waited 13.5 seconds and issued Stop. The lab signalled the relay to withhold live video 12.4 seconds after dispatching the command and released it after both Stops returned. Command latency varied. The PC kept observing pictures the whole time.

We ran build 37 first, then updated the separate preview app on each device to build 38. The phones kept their saved pairing. Build 37 used the original endpoint on the new relay. Build 38 supplied the timing pair. This controlled comparison tests a missing ending. It does not measure the frequency of natural Wi-Fi stalls.

| Android build | Original recordings | Median gap from last original picture to Stop | Median extension beyond last received publication |
| --- | ---: | ---: | ---: |
| 37 | 6 | 1,329 ms | None requested |
| 38 | 6 | 1,331 ms | 1,283 ms |

All six build 38 copies extended beyond the phone's last publication, by 1,233–1,633 ms. The longest internal gap in any replay copy was 33.33 ms. All 24 files decoded, with 7,874 frames in total. Neither the copy's duration minus the original duration nor the MP4 end time is an exact measure of recovered footage. The videos can start on different pictures, and the final sample has its own duration.

## Live game recordings

The unmodified packaged Linux relay and the packaged plugins ran in isolated PengVIn and Vodka profiles with separate saves and frame generation off. We checked the files against the distribution. The local model service was stopped during gameplay. The handsets used build 38 previews built from the same source with a separate package name. Both the live tests and replays used the same Wi-Fi router for PC and phones. We checked the active relay connections, WLAN routes and empty ADB forward and reverse lists. REDMAGIC used USB instrumentation and Fold7 used wireless ADB.

Each game ran two 54-second moving sweeps at JPEG quality 62. Both phones recorded together. We reversed the look direction every 56 commands. Trial 1 used on-screen buttons and trial 2 used injected Volume Down events. The tests exercised the in-game viewfinder and Android recording paths. They did not measure the handset camera, mechanical switches, live Android tile latency or physical display timing.

| Runner and input | Phone | Last encoded picture to Stop (ms) | Extra publication time in copy (ms) | Gaps over 250 ms, original / copy |
| --- | --- | ---: | ---: | ---: |
| PengVIn button | Fold7 | 494 | 396 | 9 / 0 |
| PengVIn button | REDMAGIC | 166 | 83 | 5 / 0 |
| PengVIn volume | Fold7 | 19 | 0 | 22 / 0 |
| PengVIn volume | REDMAGIC | 252 | 218 | 22 / 0 |
| Vodka button | Fold7 | 16 | 0 | 6 / 0 |
| Vodka button | REDMAGIC | 34 | 0 | 3 / 0 |
| Vodka volume | Fold7 | 17 | 0 | 14 / 0 |
| Vodka volume | REDMAGIC | 18 | 0 | 11 / 0 |

The three runs with gaps above 100 ms all recovered later publications. The other five ended within 34 ms of Stop. These Vodka runs did not exercise a large natural delay near Stop. The two columns use different references. The last received publication can be later than the last encoded picture, and the original can have timing corrections. Neither value establishes an exact physical shutter time.

All eight requested copies saved. Their longest internal gap was 199.17 ms. They appeared 6.87–13.85 seconds after the slower Stop returned, measured by polling. The 16 game movies contained 16,136 frames. All 40 transferred movies including the replays matched their handset SHA-256 digests and decoded with strictly increasing timestamps, an opening keyframe, a single silent 512 × 512 AVC track and changing pictures.

### Reading the [per-recording CSV](camera-stop.csv)

- One row covers an original and its copy. Replay trials 1–3 use build 37 and trials 4–6 use build 38. Trial numbers restart for gameplay.
- `hold_ms` measures the test signal interval on the desktop, including the time to receive both Stop replies. It is empty during gameplay.
- `wallUs` covers queue attachment to detachment. `spanUs` is the original's encoded presentation span. `firstMappedUs` is the estimated time of the first arrival's publication relative to Record. `beforeStart` counts early pictures skipped, `correctedUs` sums timing lead corrections and `overflow` counts dropped queue entries.
- `recoveredUs` measures how much later the final downloaded publication was than the phone's last received source timestamp. Zero means the copy did not extend past that timestamp. Build 37 has no such measurement. `copy_span_ms` excludes the MP4's final hold.
- Each file has its own frame count, duration, count of changed adjacent thumbnails, longest interval, count of intervals over 250 ms and time to first file listing after Stop. See `scripts/benchmark/clips.py --motion` for file verification.
