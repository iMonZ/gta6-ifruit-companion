package com.gta6.ifruit;

/**
 * Relate the original's longest saved gap to the PC copy in the same recording.
 * Only the game's publication clock is shared. The first phone picture comes
 * from the preview and has no reliable stamp. Discard ambiguous matches without
 * interrupting either save. Only the resulting player position and count persist.
 */
final class ClipMatch {
    // PC copies cover up to 60 s at 30 Hz plus timing jitter. Reuse the same
    // 32 KiB for both tracks. A longer phone recording still saves normally.
    private final long[] pts = new long[2048], source = new long[2048];
    private int inputs, samples, inside;
    private long from = -1, until;
    private boolean valid = true;

    void submitted(long ptsUs, long sourceUs) {
        if (!valid) return;
        boolean first = inputs == 0;
        boolean missing = sourceUs < 0 && !(first && from < 0);
        boolean unordered = first ? ptsUs != 0
                : ptsUs <= pts[inputs - 1] || sourceUs <= source[inputs - 1];
        // SourceCopy uses the first returned publication as its own time zero.
        boolean shifted = from >= 0 && !first && ptsUs != sourceUs - source[0];
        if (inputs == pts.length || missing || unordered || shifted) {
            valid = false;
            return;
        }
        pts[inputs] = ptsUs;
        source[inputs++] = sourceUs;
    }

    // Called from the existing MediaExtractor pass, after all codec submissions.
    void saved(long timeUs) {
        if (!valid) return;
        if (samples >= inputs || timeUs < 0 || Math.abs(pts[samples] - timeUs) > 1000) {
            valid = false;
            return;
        }
        long stamp = source[samples++];
        if (from >= 0 && stamp > from && stamp < until) inside++;
    }

    void beginCopy(ClipPolicy.Timeline original) {
        int start = original.gapIndex();
        if (!valid || samples != inputs || start < 0 || start + 1 >= samples || source[start] < 0) {
            valid = false;
            return;
        }
        from = source[start];
        until = source[start + 1];
        inputs = samples = 0;
    }

    long positionMs() {
        if (!valid || from < 0 || samples != inputs || inside == 0
                || source[0] > from || source[samples - 1] < until) return -1;
        return (from - source[0]) / 1000;
    }

    int inside() { return positionMs() < 0 ? 0 : inside; }
}
