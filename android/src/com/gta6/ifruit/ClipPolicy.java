package com.gta6.ifruit;

/** A video belongs to one displayed camera, including on unscoped Vodka input. */
final class ClipPolicy {
    static final int SIDE = 512;
    static final int FPS = 30;
    static final long PERIOD_US = 1_000_000L / FPS;
    static final long RESERVE = 64L * 1024 * 1024;

    // After a manual Stop the transfer contains only pictures already captured.
    // Input readiness can change while we stay on this camera.
    static boolean sameCamera(CompanionClient.Status s, long route) {
        return s != null && route > 0 && route <= 0xffff_ffffL && s.routeId == route
                && (s.camera || s.reportedCamera) && s.phoneVisible && !s.stowing;
    }

    static boolean matches(PhoneSession client, long route, long stamp, int width, int height, long now) {
        CompanionClient.Status s = client == null ? null : client.status;
        return sameCamera(s, route) && stamp == route
                && width == SIDE && height == SIDE * 2 && client.routePresented()
                && client.allowsCamera(s.inputRoute(), now, now, 0);
    }

    static boolean enoughSpace(long available) { return available > RESERVE; }

    static boolean playable(int frames, long lengthUs, boolean hasKey) {
        return hasKey && frames >= 2 && lengthUs >= 250_000;
    }

    // Play one second of context before the measured interval, if available.
    static int reviewStart(long gapMs, int durationMs) {
        return gapMs < 0 || gapMs >= durationMs ? -1 : Math.max(0, (int) gapMs - 1000);
    }

    /** Summarize the saved track in constant memory, independently of encoder counters. */
    static final class Timeline {
        private int count, pauses, longestIndex;
        private long last, longest, longestAt, excess;

        boolean add(long timeUs, long bytes, boolean sync) {
            if (bytes <= 0 || (count == 0 ? timeUs != 0 || !sync : timeUs <= last)) return false;
            long gap = timeUs - last;
            if (gap > 250_000) {
                pauses++;
                excess += gap - 250_000;
            }
            if (gap > longest) {
                longest = gap;
                longestAt = last;
                longestIndex = count - 1;
            }
            last = timeUs;
            count++;
            return true;
        }

        boolean complete(int encoded, long spanUs) {
            // The MP4 track timescale may round presentation times.
            return count == encoded && count >= 2 && spanUs >= 250_000
                    && Math.abs(last - spanUs) <= 1_000;
        }

        // Zero is a valid opening gap. Never parse rounded display text.
        int gapIndex() { return pauses == 0 ? -1 : longestIndex; }
        long gapMs() { return pauses == 0 ? -1 : longestAt / 1000; }

        String details() {
            String timing = String.format(java.util.Locale.US,
                    "%d frames over %.2f seconds\nLongest frame interval %d ms at %.2f s",
                    count, last / 1_000_000.0, Math.round(longest / 1000.0), longestAt / 1_000_000.0);
            if (pauses == 0) return timing + "\nNo intervals over 250 ms";
            return timing + "\nIntervals over 250 ms · " + pauses
                    + "\nExtra time beyond 250 ms · " + Math.round(excess / 1000.0) + " ms"
                    + "\n\nLong intervals can make motion look uneven.";
        }
    }
}
