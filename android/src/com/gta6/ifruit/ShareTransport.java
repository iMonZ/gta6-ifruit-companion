package com.gta6.ifruit;

/** Per-share policy. Only authenticated feedback advances a quality window. */
final class ShareTransport {
    static final int AUTO = 0, TCP = 1, UDP = 2;
    private static final int WINDOW = 48;
    private final int mode;
    private int samples, refreshes, holes, badWindows;
    private boolean refreshing;
    private long retryAt, cooldown = 30_000;

    ShareTransport(int mode) {
        this.mode = mode;
    }

    boolean probe(long now) {
        return (mode == AUTO || mode == UDP) && now >= retryAt;
    }

    void fallback(long now, boolean supported) {
        // Don't probe an old relay again. A manual UDP preference retains
        // the original once-per-share fallback after a hard failure.
        retryAt = mode == AUTO && supported ? now + cooldown : Long.MAX_VALUE;
        cooldown = Math.min(120_000, 2 * cooldown);
        samples = refreshes = holes = badWindows = 0;
        refreshing = false;
    }

    boolean congested(long skipped, int code) {
        if (mode != AUTO) return false;
        // A missing reply may be a dropped ACK, not lost video. Require
        // repeated gaps or decoder refreshes across two full windows.
        if (skipped > 0) ++holes;
        // A chain of refused predictions until the next IDR is one
        // recovery incident, even when a batch straddles a window.
        if (code == 205 && !refreshing) ++refreshes;
        refreshing = code == 205;
        if (++samples < WINDOW) return false;
        if (refreshes >= 2 || holes >= 5) {
            ++badWindows;
        } else {
            badWindows = 0;
        }
        samples = refreshes = holes = 0;
        return badWindows >= 2;
    }
}
