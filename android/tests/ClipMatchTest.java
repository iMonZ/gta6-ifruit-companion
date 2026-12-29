package com.gta6.ifruit;

public final class ClipMatchTest {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    // The opening preview has no publication time. The clock was corrected
    // between frames 1 and 2. Gap endpoints are source 2.4 and 3.0 seconds.
    private static ClipMatch phone() {
        ClipMatch match = new ClipMatch();
        long[] pts = {0, 200_000, 360_000, 960_000, 1_560_000};
        long[] source = {-1, 2_200_000, 2_400_000, 3_000_000, 3_600_000};
        ClipPolicy.Timeline timeline = new ClipPolicy.Timeline();
        for (int i = 0; i < pts.length; i++) match.submitted(pts[i], source[i]);
        for (long stamp : pts) {
            check(timeline.add(stamp, 10, stamp == 0));
            match.saved(stamp);
        }
        check(timeline.gapMs() == 360);
        match.beginCopy(timeline);
        return match;
    }

    private static void verify(long expected, long... source) {
        ClipMatch m = phone();
        for (long s : source) m.submitted(s - source[0], s);
        for (long s : source) m.saved(s - source[0]);
        check(m.positionMs() == expected);
    }

    public static void main(String[] args) {
        verify(200, 2_200_000, 2_400_000, 2_500_000, 2_990_000, 3_000_000, 3_500_000);
        verify(0, 2_400_000, 2_900_000, 3_100_000);
        verify(-1, 2_400_000, 3_000_000); // Neither endpoint counts.
        verify(-1, 2_500_000, 2_900_000, 3_100_000); // Trimmed start.
        verify(-1, 2_200_000, 2_500_000, 2_900_000); // Trimmed end.
        verify(-1, 2_200_000, 2_500_000, 2_300_000, 3_100_000);

        ClipMatch m = phone();
        m.submitted(0, 2_100_000);
        m.submitted(450_000, 2_550_000);
        m.submitted(950_000, 3_050_000);
        m.saved(0);
        m.saved(450_004);
        check(m.positionMs() == -1);
        m.saved(949_997);
        check(m.positionMs() == 300 && m.inside() == 1);
        m.saved(1_200_000);
        check(m.positionMs() == -1);
        m = phone();
        m.submitted(0, 2_100_000);
        m.submitted(450_000, 2_550_000);
        m.submitted(950_000, 3_050_000);
        m.saved(0);
        m.saved(440_000);
        m.saved(950_000);
        check(m.positionMs() == -1);

        ClipPolicy.Timeline opening = new ClipPolicy.Timeline();
        check(opening.add(0, 1, true) && opening.add(600_000, 1, false));
        m = new ClipMatch();
        m.submitted(0, -1);
        m.submitted(600_000, 600_000);
        m.saved(0);
        m.saved(600_000);
        m.beginCopy(opening);
        for (long t = 0; t <= 600_000; t += 100_000) m.submitted(t, t);
        for (long t = 0; t <= 600_000; t += 100_000) m.saved(t);
        check(m.positionMs() == -1);
        // If the game's PC clock and the copy timeline disagree, keep both
        // clips available without a comparison shortcut.
        m = phone();
        m.submitted(0, 2_200_000);
        m.submitted(390_000, 2_600_000);
        m.submitted(800_000, 3_000_000);
        m.saved(0);
        m.saved(390_000);
        m.saved(800_000);
        check(m.positionMs() == -1 && m.inside() == 0);

        // Long recordings exhaust the optional index, never the recorder.
        m = new ClipMatch();
        ClipPolicy.Timeline longTake = new ClipPolicy.Timeline();
        for (int i = 0; i < 100_000; i++) {
            long time = i * 40_000L + (i > 2 ? 500_000 : 0);
            m.submitted(time, i == 0 ? -1 : time);
            check(longTake.add(time, 10, i == 0));
        }
        for (int i = 0; i < 100_000; i++) m.saved(i * 40_000L + (i > 2 ? 500_000 : 0));
        m.beginCopy(longTake);
        for (long t = 0; t <= 1_000_000; t += 100_000) m.submitted(t, t);
        for (long t = 0; t <= 1_000_000; t += 100_000) m.saved(t);
        check(m.positionMs() == -1);
        System.out.println("Phone gap comparison tests passed");
    }
}
