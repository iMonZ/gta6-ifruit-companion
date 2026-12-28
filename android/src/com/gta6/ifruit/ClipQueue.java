package com.gta6.ifruit;

/** A private recording lane. The live decoder continues to take only the newest JPEG. */
final class ClipQueue {
    static final int CAPACITY = 12;
    private static final int MAX_BYTES = 384 * 1024;
    private static final long PERIOD_US = 33_333;

    // A single blocked read can approach the socket timeout. A late picture
    // is useful in a movie even when a newer one is ready for the live view.
    private static final long MAX_LATE_US = 3_500_000;
    private static final long MAX_EARLY_US = 1_000_000;

    static final class Sample {
        byte[] bytes = new byte[0];
        int length;
        long ptsUs;
    }

    private final long route;
    private final Sample[] ring = new Sample[CAPACITY];
    private int first, count;
    private boolean closed;
    private long baseUs = -1, startUs, lastUs, dueUs = PERIOD_US;
    int received, timed, overflow, sampled;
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
        received++;
        long pts = elapsedUs;
        long source = frame.publishedUs();
        if (source >= 0) {
            if (firstSource < 0) firstSource = source;
            lastSource = source;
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
                pts = mapped;
                timed++;
            } else {
                baseUs = -1;
            }
        } else {
            baseUs = -1;
        }
        // Keep the 30 Hz phase through minor scheduling jitter. A slightly early
        // picture must not cost a full interval. Never manufacture duplicate frames.
        if (pts - lastUs < PERIOD_US / 2 || pts < dueUs - 5_000) return;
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
        count++;
        sampled++;
        notifyAll();
    }

    // Return the previous slot only after the encoder has finished using it.
    synchronized Sample take(Sample spare) throws InterruptedException {
        while (!closed && count == 0) wait();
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
