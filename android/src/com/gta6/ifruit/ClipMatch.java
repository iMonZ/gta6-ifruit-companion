package com.gta6.ifruit;

/** Find the longest saved phone gap with extra pictures in the paired PC copy. */
final class ClipMatch {
    // The two tracks share a 32 KiB budget. Keep absolute game times at full
    // precision. Relative microseconds fit in an int for over 35 minutes.
    private final long[] source = new long[2048];
    private final int[] phone = new int[2048], copy = new int[2048];
    private int inputs, samples, phoneCount, inside;
    private long base = -1, position = -1, phonePosition = -1;
    private boolean valid = true;

    void submitted(long ptsUs, long sourceUs) {
        if (!valid) return;
        boolean pc = phoneCount > 0;
        int[] pts = pc ? copy : phone;
        boolean first = inputs == 0;
        // Only the opening preview on the phone can lack a game timestamp.
        boolean missing = sourceUs < 0 && !(first && !pc);
        boolean unordered = first ? ptsUs != 0
                : ptsUs <= pts[inputs - 1] || (!pc && sourceUs <= source[inputs - 1]);
        // SourceCopy uses the first returned publication as time zero. This
        // relation also ensures its publication times strictly increase.
        if (pc && first) base = sourceUs;
        if (inputs == pts.length || ptsUs > Integer.MAX_VALUE || missing || unordered
                || (pc && ptsUs != sourceUs - base)) {
            valid = false;
            return;
        }
        if (!pc) source[inputs] = sourceUs;
        pts[inputs++] = (int) ptsUs;
    }

    // MediaExtractor runs after all submissions for each track. Rank gaps by
    // actual phone MP4 times, but compare pictures on the shared game clock.
    void saved(long timeUs) {
        if (!valid) return;
        int[] pts = phoneCount == 0 ? phone : copy;
        if (samples >= inputs || timeUs < 0 || timeUs > Integer.MAX_VALUE
                || Math.abs(pts[samples] - timeUs) > 1000) {
            valid = false;
            return;
        }
        if (phoneCount == 0) phone[samples] = (int) timeUs;
        samples++;
        if (phoneCount > 0 && samples == inputs) select();
    }

    void beginCopy(ClipPolicy.Timeline original) {
        if (!valid || samples != inputs || original.gapMs() < 0) {
            valid = false;
            return;
        }
        phoneCount = samples;
        inputs = samples = 0;
    }

    private void select() {
        int next = 0, longest = ClipPolicy.PAUSE_US;
        for (int i = 1; i < phoneCount; i++) {
            int duration = phone[i] - phone[i - 1];
            if (duration <= longest || source[i - 1] < base) continue;
            long start = source[i - 1] - base, end = source[i] - base;
            if (end > copy[samples - 1]) break;
            // Phone intervals are ordered and disjoint. Exclude both endpoints.
            while (next < samples && copy[next] <= start) next++;
            int first = next;
            while (next < samples && copy[next] < end) next++;
            if (next == first) continue;
            longest = duration;
            inside = next - first;
            position = start / 1000;
            phonePosition = phone[i - 1] / 1000;
        }
    }

    long positionMs() { return valid && samples == inputs ? position : -1; }
    long phoneMs() { return positionMs() >= 0 ? phonePosition : -1; }
    int inside() { return positionMs() >= 0 ? inside : 0; }
}
