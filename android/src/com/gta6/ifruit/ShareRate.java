package com.gta6.ifruit;

/** Per-encoder control. Sizes are hints for future pictures, never truncation limits. */
final class ShareRate {
    static final int MAX = 1_800_000, MIN = 900_000;
    // A detailed scene can produce large keyframes even on a healthy link.
    // Reserve the bottom two steps for actual delivery pressure.
    static final int SIZE_FLOOR = 1_500_000;
    static final int LARGE_KEY = 32 * 1024;
    private int target = MAX, largeKeys, late;
    private long nextCut, nextRaise, healthyAt;

    int target() { return target; }

    private void reduce(long now, int amount) {
        nextRaise = now + 4000;
        if (now < nextCut) return;
        target = Math.max(MIN, target - amount);
        nextCut = now + 1000;
        largeKeys = late = 0;
    }

    // A refresh merits immediate relief. Require repeated backpressure for
    // a slower write or feedback backlog to avoid reacting to one heartbeat.
    void pressure(long now, boolean refresh, boolean delayed) {
        late = delayed ? late + 1 : 0;
        if (refresh || late >= 2) {
            healthyAt = now + 4000;
            reduce(now, 300_000);
        }
    }

    void picture(long now, boolean key, int bytes) {
        if (!key) return;
        if (target < SIZE_FLOOR && now >= healthyAt) {
            // Recover the congestion discount even when intra frames remain big.
            target = Math.min(SIZE_FLOOR, target + 100_000);
            healthyAt = nextRaise = now + 3000;
            largeKeys = 0;
        } else if (bytes > LARGE_KEY) {
            nextRaise = now + 4000;
            if (target > SIZE_FLOOR && ++largeKeys >= 2)
                reduce(now, Math.min(150_000, target - SIZE_FLOOR));
        } else {
            largeKeys = 0;
            if (target >= SIZE_FLOOR && bytes <= LARGE_KEY * 7 / 8 && now >= nextRaise && target < MAX) {
                target = Math.min(MAX, target + 100_000);
                nextRaise = now + 3000;
            }
        }
    }
}
