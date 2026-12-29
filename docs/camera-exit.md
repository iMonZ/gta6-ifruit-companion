# Repeated Exit in Camera

**All 18 double-Exit trials on the final plugins produced one Back press and a matching portrait.** All three separate single exits also returned to portrait. The longer PengVIn press coincided with slower responses.

A returning portrait can hide a second Back press. On the previous stock Vodka plugin all six double-Exit trials showed the portrait and dispatched two Back presses. On PengVIn this happened once, on the first pair after loading.

## What changed

One pending Camera Exit now covers another Exit or single controller Back on that screen. The guard starts when the game input API accepts the key, even if a previous attempt to inject it failed. It ends on a screen change or the next game tick at least 350 ms later. A player can retry after that. We never send a second key automatically. Explicit button sequences and the Lock command retain their existing behavior.

PengVIn now requests a 130 ms hold for Camera **Exit**. The game tick releases it early when the camera changes, the game loses focus or the phone closes. Actual release times depend on game ticks. Other camera buttons, explicitly requested controller durations and the 55 ms Vodka press are unchanged.

The [regression tests](../pengvin/ifruit-companion/src/server.rs) cover requests arriving before dispatch, delayed injection, repeated presses after dispatch, controller Back, an explicit retry, a new Camera activation and rejection of an old screen ID.

## Why change the PengVIn press length?

The first candidate combined requests but kept the 55 ms press. On its first PengVIn trial the API reported one Back and the game stayed in Camera. Both the picture and status were still on route 5 after the six-second timeout. We confirmed the viewfinder on the game display. A separate 130 ms controller Back returned to portrait on route 6. The next five repeated trials and one single Exit on the original candidate worked. A different press length and a later retry happened together, so this cannot establish why the first press was missed.

## Comparing builds

Each row counts actual sends of a second Exit on the same screen. The timing column covers the five scheduled trials after warmup, including any where the screen changed too early for the repeat. The previous and first candidate builds used 55 ms on both hosts. The final build uses 130 ms on PengVIn only.

| Runner and build | SHA-256 prefix | One dispatch per actual repeat | Median first Exit to portrait JPEG |
| --- | --- | ---: | ---: |
| PengVIn 0.3.3 previous | `ebe5c86bbb86fdf8` | 4/5 | 157 ms |
| PengVIn with guard | `4f7eed194a359d5d` | 6/6, one timeout | 134 ms |
| PengVIn final, session 1 | `8715bfc339f9393a` | 6/6 | 213 ms |
| PengVIn final, session 2 | same | 6/6 | 219 ms |
| Vodka 0.9.0-rc.2 previous | `0555e27c99a468ce` | 0/6 | 228 ms |
| Vodka with guard | `1608e77071ecf94c` | 6/6 | 226 ms |
| Vodka final | `cc608e95e74c78b9` | 6/6 | 230 ms |

The final Vodka ZIP was rebuilt after the PengVIn hold change. We repeated the test with its new ASI. The final median was within 2 ms of the previous build.

The previous PengVIn build changed screens before one planned 110 ms repeat. The script skipped it. The guard-only PengVIn timeout occurred on the warmup with a requested zero gap. The script sent both requests together but did not preserve their exact spacing on timeout.

**PengVIn took longer with the new hold.** The final sessions took about 79 and 85 ms longer at the median than the guard-only candidate. Both final sessions returned the portrait after every repeated and single Exit. We kept the longer press for now. These small, sequential samples do not isolate the effects of scene timing or prove the intermittent miss is gone.

## How we measured

On December 29, 2026 we used a copy of the same save in separate 1920 × 1080 Linux sessions on an RX 7900 XTX. The character left the parked truck and stood on foot. Both games used warm caches, frame generation off and a local WebSocket client through the game-managed relay. Stock Vodka ran under Proton Experimental with VISE 0.9.8. The video observer wrote to RAM. We paused the local model during trials and checked its health after restoring it. We checked each plugin against its unpacked archive, verified the process mapping for Vodka and checked the temporary module name and managed relay on PengVIn. PengVIn removes the temporary module file after loading, so we could compare the staged file only. The first PengVIn mapping check expected the original file name. We verified the temporary mapping before taking samples.

The [probe](../scripts/benchmark/README.md#repeated-camera-exit) checked the home icons before each Camera tap. It sent a second Exit only while the first screen was still current. A blank send interval means no timed repeat was observed. The counter records successful key injection. The returning picture confirms a game response. Neither measurement alone proves the player saw the right result.

The [trial data](camera-exit.csv) keep the warmups and the failure. Each session began with a requested zero-gap pair followed by five pairs at 70, 110, 110, 70 and 0 ms. We separately exercised a single Exit after each candidate or final set. Single rows have empty dispatch counts because the regular single-Exit probe measures the returned picture only. Timing medians exclude both the warmup and the separate single Exit on every build. The two desktop viewers received the measured portraits within 1.4 ms of each other. The first two Vodka observers encoded both a missing marker and a timestamp of zero as zero, making the first Camera frame ambiguous. Later observers record marker presence separately. All times start at the first request and end on the desktop, before handset delivery, drawing or physical scanout.


We verified all 108 original save hashes after the runs. A [separate Android check](camera-exit-recording.md) covers single Exit during recording. No Android device took part in this desktop comparison. It cannot establish Wi-Fi latency, behavior during recording, controller feel, performance on Bogdy or the standalone source kit, or reliability across saves and long sessions.
