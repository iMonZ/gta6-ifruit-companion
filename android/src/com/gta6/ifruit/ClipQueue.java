package com.gta6.ifruit;

import static com.gta6.ifruit.ClipPolicy.PERIOD_US;

/** A private recording lane. The live decoder continues to take only the newest JPEG. */
final class ClipQueue {
    static final int CAPACITY = 12;
    private static final int MAX_BYTES = 384 * 1024;

    // A single blocked read can approach the socket timeout. A late picture
    // is useful in a movie even when a newer one is ready for the live view.
    private static final long MAX_LATE_US = 3_500_000;
    private static final long MAX_EARLY_US = 1_000_000;

    // Owned by one Reader. Keep only the best arrival in each recent second.
    // The largest source-minus-arrival offset has the least transport delay.
    // No need for synchronized wall clocks or a buffer of pre-record pictures.
    static final class Clock {
        private static final long SECOND = 1_000_000;
        private final long[] bucket = new long[4], offset = new long[4];
        private long route, previous = -1;
        private int filled, current;

        void observe(MjpegStream.Jpeg frame, long arrivalUs) {
            long source = frame.publishedUs();
            long id = frame.routeId();
            if (id != route || source < 0 || source < previous) filled = 0;
            route = id;
            previous = source;
            if (source < 0) return;
            if (filled == 0 || arrivalUs - bucket[current] >= SECOND) {
                current = (current + 1) % bucket.length;
                filled = Math.min(filled + 1, bucket.length);
                bucket[current] = arrivalUs;
                offset[current] = source - arrivalUs;
            } else {
                offset[current] = Math.max(offset[current], source - arrivalUs);
            }
        }

        void attach(ClipQueue queue, long nowUs) {
            if (route != queue.route) return;
            for (int i = 0; i < filled; i++) {
                int slot = (current + bucket.length - i) % bucket.length;
                if (nowUs - bucket[slot] >= bucket.length * SECOND) break;
                queue.baseUs = Math.max(queue.baseUs, nowUs + offset[slot]);
            }
            queue.calibrated = queue.baseUs >= 0;
        }
    }

    // Track only timing pairs. Pick a recent picture with little queueing
    // delay, even if the last read before Stop was part of a delayed burst.
    private final long[] stamps = new long[128], arrivals = new long[128];
    private int nextStamp, history;
    private boolean continuous = true;

    static final class Anchor {
        final long source, elapsed;

        Anchor(long source, long elapsed) {
            this.source = source;
            this.elapsed = elapsed;
        }

        long limit(long first, long last, int seconds) {
            return Math.max(last, Math.min(source + elapsed, first + seconds * 1_000_000L));
        }
    }

    synchronized Anchor anchor() {
        if (!continuous || wallUs < 0 || lastSource - firstSource < 250_000) return null;
        int best = -1;
        for (int i = 0; i < history; i++) {
            long age = wallUs - arrivals[i];
            if (age > PERIOD_US && age <= MAX_LATE_US && stamps[i] + age > lastSource + PERIOD_US
                    && (best < 0 || stamps[i] - arrivals[i] > stamps[best] - arrivals[best]))
                best = i;
        }
        // Leave one sample period for timer granularity and clock drift.
        if (best < 0) return null;
        return new Anchor(stamps[best], wallUs - arrivals[best] - PERIOD_US);
    }

    // A manual Stop can overtake a burst still in transit. Only admit
    // already-published pictures, using exactly the PC copy's clock margin.
    // Freeze the original range and history for that independent request.
    private static final long DRAIN_US = 1_000_000;
    private long deadlineNs, cutoffUs, tailSource;
    int tailFrames;
    long stopSpanUs = -1;

    synchronized void requestStop(long elapsedUs) {
        if (closed || wallUs >= 0) return;
        wallUs = elapsedUs;
        stopSpanUs = lastUs;
        Anchor end = anchor();
        if (end == null || wallUs - lastUs < 2 * PERIOD_US) {
            close();
            return;
        }
        cutoffUs = end.source + end.elapsed;
        tailSource = lastSource;
        deadlineNs = System.nanoTime() + DRAIN_US * 1000;
        notifyAll();
    }

    static final class Sample {
        byte[] bytes = new byte[0];
        int length;
        long ptsUs, sourceUs;
    }

    private final long route;
    private final Sample[] ring = new Sample[CAPACITY];
    private int first, count;
    private boolean closed;
    private long baseUs = -1, startUs, lastUs, dueUs = PERIOD_US;
    private boolean calibrated;
    int received, timed, overflow, sampled, beforeStart;
    long wallUs = -1, firstReadUs = -1, firstMappedUs, correctedUs;
    long firstSource = -1, lastSource = -1;
    int slowReads, slowHandoffs;
    long maxReadUs, maxHandoffUs;
    private long previousReadUs = -1;

    // Reader thread only. The first read may predate the recording tap.
    synchronized void offerRead(MjpegStream.Jpeg frame, long beginUs, long endUs) {
        if (closed) return;
        long read = endUs - Math.max(0, beginUs);
        if (read > 100_000) slowReads++;
        maxReadUs = Math.max(maxReadUs, read);
        if (previousReadUs >= 0) {
            long handoff = beginUs - previousReadUs;
            if (handoff > 100_000) slowHandoffs++;
            maxHandoffUs = Math.max(maxHandoffUs, handoff);
        }
        if (previousReadUs < 0) firstReadUs = endUs;
        previousReadUs = endUs;
        offer(frame, endUs);
    }

    ClipQueue(long route) {
        this.route = route;
        for (int i = 0; i < ring.length; i++) ring[i] = new Sample();
    }

    // One JPEG is owned by the network reader. Copy only admitted compressed data.
    // A reconnect or change of screen cannot resume this clip.
    synchronized void offer(MjpegStream.Jpeg frame, long elapsedUs) {
        if (closed) return;
        if (route <= 0 || frame.routeId() != route || frame.length > MAX_BYTES) {
            close();
            return;
        }
        int[] size = MjpegStream.readJpegDimensions(frame.bytes, frame.length);
        if (size == null || size[0] != ClipPolicy.SIDE || size[1] != ClipPolicy.SIDE * 2) {
            close();
            return;
        }
        long source = frame.publishedUs();
        if (stopSpanUs >= 0) {
            long mapped = startUs + (source - baseUs);
            if (source < tailSource || source > cutoffUs || mapped > wallUs
                    || elapsedUs - mapped > MAX_LATE_US || elapsedUs - wallUs >= DRAIN_US
                    || System.nanoTime() - deadlineNs >= 0) {
                close();
                return;
            }
            if (source == tailSource) return;
            tailSource = source;
        }
        received++;
        long pts = elapsedUs;
        if (source >= 0) {
            if (baseUs < 0) {
                baseUs = source;
                startUs = elapsedUs;
            }
            long mapped = startUs + (source - baseUs);
            // Resetting the clock at a delayed packet stretches the previous
            // frame and shifts the following burst into the future. Extend
            // tolerance only for late pictures. Sampling below rejects duplicates.
            long lag = elapsedUs - mapped;
            if (lag >= -MAX_EARLY_US && lag <= MAX_LATE_US) {
                if (received == 1) firstMappedUs = mapped;
                // A lower transit delay than any seen before Record. Correct
                // only a material lead, not jitter within one sample period.
                if (calibrated && lag < -PERIOD_US) {
                    correctedUs -= lag;
                    baseUs -= lag;
                    mapped = elapsedUs;
                }
                if (mapped < 0) {
                    beforeStart++;
                    return;
                }
                pts = mapped;
                timed++;
            } else {
                baseUs = -1;
                continuous = false;
                calibrated = false;
            }
            if (stopSpanUs < 0) remember(source, elapsedUs);
        } else {
            baseUs = -1;
            continuous = false;
            calibrated = false;
        }
        // Keep the 30 Hz phase through minor scheduling jitter. A slightly early
        // picture must not cost a full interval. Never manufacture duplicate frames.
        if (pts - lastUs < PERIOD_US / 2 || pts < dueUs - 5_000) return;
        if (stopSpanUs >= 0) tailFrames++;
        lastUs = pts;
        dueUs = Math.max(dueUs + PERIOD_US, pts + PERIOD_US - 5_000);
        if (count == ring.length) {
            first = (first + 1) % ring.length;
            count--;
            overflow++;
        }
        Sample next = ring[(first + count) % ring.length];
        if (next.bytes.length < frame.length)
            next.bytes = new byte[Math.min(MAX_BYTES, Math.max(frame.length, next.bytes.length * 2))];
        System.arraycopy(frame.bytes, 0, next.bytes, 0, frame.length);
        next.length = frame.length;
        next.ptsUs = pts;
        next.sourceUs = source;
        count++;
        sampled++;
        notifyAll();
    }

    private void remember(long source, long elapsedUs) {
        if (firstSource < 0) firstSource = source;
        if (source < lastSource) continuous = false;
        if (continuous && source > lastSource) {
            stamps[nextStamp] = source;
            arrivals[nextStamp] = elapsedUs;
            nextStamp = (nextStamp + 1) % stamps.length;
            history = Math.min(history + 1, stamps.length);
        }
        lastSource = source;
    }

    // Return the previous slot only after the encoder has finished using it.
    synchronized Sample take(Sample spare) throws InterruptedException {
        while (!closed && count == 0) {
            if (stopSpanUs < 0) {
                wait();
            } else {
                long remaining = deadlineNs - System.nanoTime();
                if (remaining <= 0) close();
                else wait(remaining / 1_000_000, (int) (remaining % 1_000_000));
            }
        }
        if (count == 0) return null;
        Sample sample = ring[first];
        ring[first] = spare;
        first = (first + 1) % ring.length;
        count--;
        return sample;
    }

    synchronized void close() {
        closed = true;
        notifyAll();
    }
}
