package com.gta6.ifruit;

import static com.gta6.ifruit.ShareStats.Path.*;

public final class ShareStatsTest {
    public static void main(String[] args) {
        ShareStats stats = new ShareStats();
        if (stats.snapshot(0).latest != null) throw new AssertionError("stale session");
        stats.sent(JPEG, 50000, 0);
        stats.reply(JPEG, 2000000, false);
        ShareStats.Snapshot still = stats.snapshot(1);
        stats.sent(UDP, 150000, 1000);
        stats.reply(UDP, 5000000, true);
        stats.sent(TCP, 50000, 10000);
        for (int i = 1; i <= 20; i++) {
            stats.reply(TCP, i * 1000000L, false);
            stats.encoded(i * 1000000L);
        }
        stats.stop(2000000000L, "About 8.1 mAh over 75 s");
        stats.stop(3000000000L, "stale");
        stats.sent(UDP, 1000, 5000);
        stats.encoded(0);
        stats.reply(TCP, 100, false);
        ShareStats.Snapshot data = stats.snapshot(6000000000L);
        if (still.report().contains("Whole phone battery") || !data.report().contains("8.1 mAh over 75 s")
                || still.latest != JPEG || still.bytes != 50000 || still.sent[TCP.ordinal()] != 0
                || data.latest != TCP || data.refreshes != 1 || data.feedback[UDP.ordinal()].length != 0
                || data.feedback[TCP.ordinal()].length != 20 || data.encode.length != 20
                || !data.report().contains("1.00 Mbit/s") || !data.report().contains("10.5 ms median · 19.0 ms p95"))
            throw new AssertionError(data.report());
        ShareStats longRun = new ShareStats();
        for (int i = 0; i < 10000; i++) longRun.reply(UDP, i, false);
        long[] recent = longRun.snapshot(0).feedback[UDP.ordinal()];
        java.util.Arrays.sort(recent);
        if (recent.length != ShareStats.WINDOW || recent[0] != 10000 - recent.length
                || recent[recent.length-1] != 9999) throw new AssertionError("window did not rotate");
        System.out.println("Share report tests passed");
    }
}
