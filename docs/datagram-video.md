# Encrypted datagrams and TCP fallback in 0.9.0

The 30-second results below cover the first datagram build, `4551e7b`. See the [extended Wi-Fi tests](extended-wifi.md) for the revised receiver, keyframe policy and Vodka presentation.

This report describes the original opt-in implementation. See [adaptive transport](adaptive-video.md) for current defaults. These early tests showed no consistent reduction in time from encoder output to first visible picture. Both PengVIn sessions with UDP enabled stayed on UDP. Both initial Vodka sessions with UDP enabled switched to TCP.

## First attempts with moving camera footage over Wi-Fi

Each arrow compares the current TCP path with the first attempt with UDP enabled. Durations are in milliseconds. Frame age includes repeated observations. Output to visible starts at encoder output and ends at the first observed capture for each distinct matched picture. [First attempts](datagram-090-wifi.csv)

| Game | Phone | Video with UDP enabled | Output to visible p50 | p95 | Age p50 | Age p95 | Max age | Desktop p50 | Mbit/s |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | UDP | 57.5 → 63.0 | 80.5 → 91.5 | 148.2 → 137.4 | 181.0 → 172.8 | 328.2 → 306.8 | 15.3 → 17.3 | 2.197 → 2.175 |
| PengVIn | REDMAGIC | UDP | 71.7 → 69.2 | 95.0 → 99.8 | 152.4 → 149.9 | 198.0 → 190.0 | 373.1 → 216.1 | 15.2 → 14.9 | 2.16 → 2.222 |
| Vodka | Fold7 | Mixed | 79.8 → 78.9 | 113.5 → 109.9 | 156.7 → 154.7 | 207.8 → 204.9 | 598.6 → 514.7 | 27.8 → 28.0 | 2.199 → 2.127 |
| Vodka | REDMAGIC | Mixed | 89.1 → 92.8 | 114.3 → 124.7 | 181.9 → 171.5 | 273.9 → 220.7 | 894.0 → 562.6 | 27.8 → 28.0 | 2.092 → 2.229 |

## What the relay actually received on Vodka

Mixed means the relay received both UDP and TCP video within one measurement. We retried up to twice for each phone after a switch. The counts include completed AVC pictures before the freshness check. A switch can also send a JPEG. [Repeat attempts](datagram-090-retries.csv)

| Phone | Attempt | Transport | UDP / TCP pictures | Output to visible p50 | Age p50 / p95 | Max age | Desktop p50 | Mbit/s |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fold7 | 1 | Mixed | 14 / 729 | 78.9 | 154.7 / 204.9 | 514.7 | 28.0 | 2.127 |
| Fold7 | 2 | Mixed | 292 / 422 | 73.9 | 146.1 / 191.8 | 582.3 | 27.0 | 2.302 |
| Fold7 | 3 | Mixed | 158 / 551 | 83.4 | 176.9 / 227.4 | 697.5 | 27.4 | 2.266 |
| REDMAGIC | 1 | Mixed | 679 / 59 | 92.8 | 171.5 / 220.7 | 562.6 | 28.0 | 2.229 |
| REDMAGIC | 2 | UDP | 753 / 0 | 91.8 | 180.4 / 232.0 | 273.8 | 29.4 | 2.171 |

## Pictures matched to the transport

This subset compares matched pictures from the TCP baseline with those carried by UDP across all attempts, excluding pictures after fallback. The match requires an accepted game reply and a unique length near encoder output. It excludes dropped frames and can favor the periods before a stall. Each cell shows TCP → UDP. Upload ends at the relay when a full picture is available.

| Game | Phone | Matched | Upload p50 | Upload p95 | Output to visible p50 | p95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PengVIn | Fold7 | 617 → 538 | 6.5 → 7.4 | 9.5 → 10.4 | 57.5 → 63.1 | 80.5 → 91.6 |
| PengVIn | REDMAGIC | 445 → 472 | 16.9 → 13.3 | 18.9 → 21.3 | 71.8 → 69.0 | 94.9 → 100.2 |
| Vodka | Fold7 | 521 → 332 | 4.0 → 5.5 | 8.0 → 11.8 | 79.8 → 78.0 | 113.4 → 117.9 |
| Vodka | REDMAGIC | 467 → 1037 | 21.3 → 14.4 | 24.3 → 20.4 | 89.1 → 92.1 | 114.2 → 127.5 |

## Recovery and stalls

On REDMAGIC the median time to upload a matched picture fell by 3.6 ms on PengVIn and 6.9 ms on Vodka. The latter did not translate into faster presentation. Across the four pairs, the 95th percentile of output to visible time for matched UDP pictures was higher. These are observations from short sequential runs. They do not establish a causal improvement or regression.

* The first Fold7 attempt on Vodka received only five accepted UDP pictures during the measurement before the switch. Nine more pictures arrived after a 332 ms gap and were rejected. The phone continued encoding. Ping replies from both phone and router were under 6 ms around this event. This does not isolate whether the queue was on the phone, network or host. The first accepted TCP video reply followed the last accepted UDP reply by 495 ms on Fold7 and 675 ms on REDMAGIC. No gaps in completed UDP sequence numbers were recorded during comparison windows. Missing feedback or old data can trigger fallback even with continuous sequence numbers.
* Only the second REDMAGIC attempt on Vodka delivered all measured AVC over UDP. Its last capture ended before a stall. The traffic sampler finished late at 31.02 s, including recovery traffic. The first TCP AVC followed outside that window. Its maximum observed age therefore misses the end stall. All three Fold7 shares and both REDMAGIC shares on Vodka eventually fell back. UDP stayed active in both PengVIn windows.
* We also ran two separate fault tests on Vodka. The test relay discarded the authenticated Fold7 probe, then saw its first successful TCP AVC reply 345 ms later. For REDMAGIC the test relay discarded datagrams from picture 130 onward, after accepting picture 129. The first successful TCP AVC reply came 983 ms after the first blocked fragment. Both shares continued without another consent or pairing step. These times include recovery and game acceptance. They exclude subsequent rendering.
* Two earlier Vodka launches failed before testing, one with a GPU context loss and one before the game window appeared. The next run logged verified direct D3D12 presentation before streaming. Launch failures are excluded from the timing samples.

## Using it

On the paired Android app choose **Share to game**, keep **Use hardware H.264 for motion** on and select **Prefer encrypted UDP** to reproduce the original opt-in behavior. Pairing, Android consent, the three-second tile lease, JPEG stills and stop behavior remain in place. If a trusted LAN firewall allows only TCP, sharing can continue on TCP. UDP uses the same port number as the pinned Android HTTPS listener.

## Protocol and failure handling at `4551e7b`

* Each motion burst starts with an authenticated empty frame POST containing `X-iFruit-Datagram: 1`. Only after game session acceptance can the relay return a fresh pair of independent 256-bit keys via the pinned TLS connection. The optional socket is bound to the selected IPv4 address. It accepts the HTTPS peer IP, then fixes the source port on an authenticated reachability probe. A missing offer, bind failure or unanswered probe (250 ms) leaves AVC on TLS.
* [Android Cipher](https://developer.android.com/reference/javax/crypto/Cipher) and [Go AEAD](https://pkg.go.dev/crypto/cipher#AEAD) implement AES-GCM. Picture numbers and fragment indices form a 96-bit nonce, in big-endian order. Picture zero is reserved for the probe. The independent feedback key seals one reply per completed picture. Packets are never retransmitted. The protocol is specific to iFruit Companion and has not received an independent security audit.
* A UDP payload carries at most 1,200 bytes. After the 12-byte nonce, 16-byte authentication tag and encrypted capture time and picture size, up to 1,160 bytes remain for AVC. The relay authenticates each fragment before allocating picture storage. It accepts out-of-order fragments within one picture, rejects duplicates, and discards partial frames when a newer picture starts. Total picture size stays capped at 512 KiB.
* Missing reference pictures and excess delay invoke IDR recovery. Only timely complete pictures enter the game's AVC decoder. A stalled feedback path (over 350 ms with unacknowledged pictures), repeated refresh requests or a socket error retires UDP for the share. A reliable JPEG resets decoder history before AVC restarts on TCP. The relay serializes switches against game publication. Old UDP traffic cannot overwrite the restart. Decoder rejection still selects JPEG, and session loss ends the share.
* The app keeps the TLS connection alive during UDP video. Idle JPEG or stop retires the UDP receiver. The relay also times out an inactive socket. Both paths reject pictures delayed by more than 100 ms above the best observed offset. The normal TCP-only path retains its bounded window and stale-frame recovery.

## Method and limits

We targeted 30-second windows in gameplay with the Android tile open on PengVIn and stock Vodka with VISE under Proton. The isolated sessions used 1920 × 1080. The same instrumented preview APK and relay ran both settings. We measured the bounded TCP path from `234d9d3` again with the UDP switch off. The phone shared only a test player replaying the [Parkrun camera sequence](camera-latency.md) at 25 fps with a monotonic timestamp on each picture. The two physical phones used the Qualcomm AVC hardware encoder. The exercise measures prerecorded camera footage, excluding live sensor delay, panel scanout and touch.

Each trial checked the Android Wi-Fi route, TLS peer and empty forward/reverse ADB lists. ADB handled setup and clock probes. The native relay ran separately on the PC, listening at port 53317. Relay and encoder test probes logged timestamps, lengths and status, without media payloads or keys. For each game we alternated phones. REDMAGIC ran UDP first on PengVIn and TCP first on Vodka. Fold7 used the reverse order. Network traffic and game load varied across windows. There was no synchronized idle control or power measurement.

* Frame age includes held pictures. We aligned Android uptime to the desktop by the midpoint of the shortest of three clock probes and used desktop capture midpoints. Post-encode latency includes delivery, game decoding, rendering and capture. Clock asymmetry, accepted sample counts and capture cadence can move estimates by several milliseconds.
* The main sample filter uses a contrast margin of at least 25. The [Vodka clock reader](direct-presentation.md) also fits cell centers for perspective and matches observed values to encoder inputs. The relay breakdown further requires a unique matching picture length within one second. Small differences in this subset are inconclusive.
* Receive bandwidth sums bytes received on the phone's TLS connection and authenticated UDP payload bytes, including nonce, tag and fragment metadata. It excludes lower-layer headers, Wi-Fi retries and return traffic. The relay counters verify video transport independently of the checkbox. A TLS socket stays open in UDP mode.
* Desktop frame time comes from the game HUD or title. Capture counts describe sampling cadence. UDP refresh requests can result from either excess age or incomplete pictures. A gap in completed sequence numbers cannot identify a particular lost packet or its cause.

For Vodka we located the two bright vertical borders, used the black leader to pick the row and fitted the cell centers to maximize contrast independently of decoded time. The initial fixed-threshold pass missed most of the strip on this background. We applied the same revised reader and exact encoder timestamp check to every Vodka comparison window. We excluded negative ages, which indicate a clock read from the future. We applied no upper age cutoff. Frame age and first sighting use different samples. Delay before encoding, held pictures and game frame times can move one metric without a corresponding change in the other.
