package com.gta6.ifruit;

public class ShareRateTest {
    private static void check(ShareRate rate, int expected) {
        if (rate.target() != expected) throw new AssertionError(rate.target() + " != " + expected);
    }

    public static void main(String[] args) {
        ShareRate rate = new ShareRate();
        rate.pressure(0, false, true);
        rate.pressure(40, false, false);
        rate.pressure(80, false, true);
        check(rate, ShareRate.MAX);
        rate.pressure(120, false, true);
        rate.pressure(150, true, false);
        check(rate, 1_500_000);
        rate.pressure(1150, true, false);
        check(rate, 1_200_000);
        for (int i = 2; i < 6; i++) rate.pressure(i * 1000 + 150, true, false);
        check(rate, ShareRate.MIN);
        rate.picture(9149, true, 1000);
        rate.picture(9149, true, ShareRate.LARGE_KEY);
        check(rate, ShareRate.MIN);
        rate.picture(9151, true, 45000);
        check(rate, 1_000_000);
        for (int i = 0; i < 40; i++) rate.picture(9152 + i * 1000, true, 20000);
        check(rate, ShareRate.MAX);
        rate.picture(52000, false, 65000);
        rate.picture(53000, true, 41000);
        check(rate, ShareRate.MAX);
        rate.picture(54000, true, 40000);
        check(rate, 1_650_000);
        for (int i = 55; i < 80; i++) rate.picture(i * 1000, true, 44000);
        check(rate, ShareRate.SIZE_FLOOR);
        rate.pressure(80000, true, false);
        check(rate, 1_200_000);
        for (int i = 81; i <= 90; i++) rate.picture(i * 1000, true, 44000);
        check(rate, ShareRate.SIZE_FLOOR);
        // A frame right at the limit breaks an oversize streak. A keyframe
        // must clear the lower threshold before the next recovery step.
        rate = new ShareRate();
        rate.picture(0, true, 32769);
        rate.picture(1000, true, 32768);
        rate.picture(2000, true, 32769);
        check(rate, ShareRate.MAX);
        rate.picture(3000, true, 32769);
        rate.picture(6999, true, 28672);
        rate.picture(7000, true, 28673);
        check(rate, 1_650_000);
        rate.picture(8000, true, 28672);
        rate.picture(10999, true, 28672);
        check(rate, 1_750_000);
        rate.picture(11000, true, 28672);
        check(rate, ShareRate.MAX);
        System.out.println("AVC rate limits, keyframe sizing and recovery passed");
    }
}
