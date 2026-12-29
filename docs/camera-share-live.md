# Camera Pro bandwidth sharing in PengVIn and Vodka

**Use the per-viewer default for normal play.** When two phones record together, [optional bandwidth sharing](camera-pro.md#two-phones-on-the-same-wi-fi) can help on a congested link. It shortened recorded holds in all four Vodka comparisons, with fewer saved frames. On PengVIn, the longest pause grew on both phones. The relay shares a target only when two or more secure viewers on the same timed camera route have each experienced a slow write.

## What changed

In Vodka, time holding pictures beyond 250 ms fell from **17.52% to 9.49%** of the combined recording duration. Saved frame counts went from 1,254 to 1,160 over nearly equal durations. In PengVIn, excess hold fell from **3.27% to 2.14%**, with 2,017 and 1,950 saved frames respectively. One of the four PengVIn comparisons got worse on this measure.

| Game | Phone | Budget | Saved fps | Gaps over 250 ms | Excess hold | Worst gap | Extra delay p95 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | Per viewer | 22.88 | 7 | 3.06% | 551 ms | 444 ms |
| PengVIn | Fold7 | Shared | 21.97 | 8 | 2.49% | 907 ms | 463 ms |
| PengVIn | REDMAGIC | Per viewer | 22.69 | 8 | 3.47% | 670 ms | 493 ms |
| PengVIn | REDMAGIC | Shared | 22.77 | 5 | 1.79% | 797 ms | 426 ms |
| Vodka | Fold7 | Per viewer | 13.93 | 26 | 18.19% | 974 ms | 836 ms |
| Vodka | Fold7 | Shared | 12.99 | 19 | 11.31% | 836 ms | 771 ms |
| Vodka | REDMAGIC | Per viewer | 14.65 | 23 | 16.85% | 1318 ms | 818 ms |
| Vodka | REDMAGIC | Shared | 13.66 | 19 | 7.66% | 838 ms | 680 ms |

Each row combines two recordings. Saved fps divides total frames by duration. Excess hold counts only the amount of each frame interval beyond 250 ms and divides the sum by total duration. For example, a 600 ms interval contributes 350 ms. The last column averages two per-clip 95th percentiles. It measures source publication to Android recording queue admission **relative to that clip's fastest observed delivery**. It cannot establish absolute latency, touch response or physical screen timing.

## Live checks

- Both phones viewed the same scene in each running game. One replayed its captured movement followed by fixed pans and reversals. The other recorded with zero input. We exchanged drivers and reversed the order of the two policies between drivers and games. The 743 Fold7 or 796 REDMAGIC callbacks completed on both phones in every accepted window. Only the designated driver issued movement commands.
- The phones used a separate instrumented Android build 51 and pinned HTTPS over router Wi-Fi. Fold7 used wireless debugging and REDMAGIC used USB. No ADB forwarding was active. Both games ran in isolated profiles with the same Linux test relay and the prior local packaged plugins. The test selector read a private file at subscription start. Both secure subscriptions reported the selected policy and all shared windows logged active sharing.
- The desktop recorded source metadata in RAM. The longest interval between source publications within the sampled spans was 81.17 ms on PengVIn and 46.25 ms on Vodka. The mean sizes per window averaged about 15.0 and 24.2 kB respectively. Differences in scene and source size limit comparisons between games.
- We verified all 18 transfers against handset hashes and decoded every frame. The first Vodka attempt lacked REDMAGIC callback 57 in its log despite reaching the final sample. We excluded both clips from that window and repeated it. The 16 accepted recordings contained **6,381 frames over 350.48 seconds** and no recording queue overflow.
- The 32 × 32 thumbnail test missed much of the slow movement. Optical flow tracked 2,707 of 2,712 consecutive steps in the pan segments. Observed horizontal spans ranged from 28.78 to 47.05 pixels. The estimate skips failed steps. It confirms moving pictures and does not measure camera accuracy.
- Each sampled recording queue timestamp matched a desktop publication on the same route. Three REDMAGIC files each had one MP4 presentation time more than 100 microseconds from the requested queue time. The differences were 104 microseconds in PengVIn windows 3 and 4 and 103 microseconds in Vodka window 3. We kept the existing threshold. Saved cadence is computed from MP4 timestamps alone. Queue delay uses source and admission timestamps alone. We do not claim exact queue-to-video alignment for these three clips.

## Local build and limits

The new native relay uses `IFRUIT_CAMERA_SHARE=1` for the [shared 6.4 Mbit/s target](camera-share.md#what-the-relay-changes). It is off by default. Disabling normal pacing also disables sharing. A slow writer only affects another viewer after both have experienced congestion. The setting does not cap the total link rate.

The live trials used the benchmark selector. We separately exercised the rebuilt Linux package on loopback with a fresh QR, certificate pin verification and deliberately slow HTTPS readers. Sharing activated with two readers and the option enabled. It remained inactive for a single reader, default settings and pacing disabled. Two local package builds matched across all nine checksummed artifacts. We verified that the native Linux and Windows relays and embedded PengVIn and VISE binaries contain the setting and omit the test file selector. The [packaged relay checks](camera-embedded.md) subsequently verified both embedded paths on Linux and Proton. Native Windows remains unverified. No release was published.

These are short, paired trials on one network. The games continued running as drivers and policies changed. Scenes and Wi-Fi conditions were not identical. This test covers game-to-phone Camera Pro delivery. It does not test the opposite Android mirror direction or the optional PC recording download.

[Per-clip results](camera-share-live.csv) · [Relative timing traces](camera-share-live.json.gz) · [Reproduction instructions](../scripts/benchmark/README.md#live-camera-budget-comparison)
