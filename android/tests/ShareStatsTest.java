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
        ShareStats tail = new ShareStats();
        tail.sent(UDP, 16, 0);
        tail.reply(UDP, 410_000_000L, false);
        tail.reply(UDP, 999_000_000L, true);
        tail.reply(UDP, 250_000_000L, false);
        tail.reply(UDP, -1, false);
        ShareStats.Snapshot initial = tail.snapshot(1);
        for (int i = 0; i < 300; i++) tail.reply(UDP, 20_000_000L, false);
        tail.sent(TCP, 10, 1);
        tail.reply(TCP, 300_000_000L, false);
        String report = tail.snapshot(2).report();
        if (!report.contains("20.0 ms p95") || !report.contains("1 of 302 over 250 ms · 410.0 ms max")
                || !report.contains("1 of 1 over 250 ms · 300.0 ms max")
                || !initial.report().contains("1 of 2 over 250 ms · 410.0 ms max"))
            throw new AssertionError(report);
        System.out.println("Share report tests passed");
    }
}
