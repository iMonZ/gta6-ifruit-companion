package com.gta6.ifruit;

public final class ShareBatteryTest {
    private static void expect(ShareBattery b, String fragment) {
        String result = b.report();
        if (!result.contains(fragment)) throw new AssertionError(result);
        if (!fragment.contains("mWh") && !fragment.contains("mAh")
                && (result.contains("mWh") || result.contains("mAh")))
            throw new AssertionError("Spurious reading " + result);
    }

    private static ShareBattery start() {
        ShareBattery b = new ShareBattery();
        b.sample(10_000, 15_000_000_000L, 4_000_000);
        return b;
    }

    public static void main(String[] args) {
        ShareBattery b = start();
        b.sample(40_000, 14_950_000_000L, 3_988_000);
        b.sample(69_999, 14_910_000_000L, 3_978_000);
        expect(b, "one minute");
        b.sample(70_000, 14_910_000_000L, 3_978_000);
        expect(b, "90.0 mWh over 60 s");
        b.powered();
        b.sample(80_000, 14_900_000_000L, 3_976_000);
        expect(b, "external power");

        b = start();
        b.sample(20_000, Long.MIN_VALUE, 3_998_000);
        b.sample(70_000, 14_900_000_000L, 3_978_500);
        expect(b, "21.5 mAh over 60 s");
        b.unknown();
        expect(b, "unavailable");

        b = start();
        b.sample(70_000, 15_000_000_000L, 4_000_000);
        expect(b, "longer");
        b.sample(80_000, 14_910_000_000L, 3_978_000);
        expect(b, "longer");
        b.sample(90_000, 15_100_000_000L, 4_000_001);
        b.sample(100_000, 14_000_000_000L, 3_800_000);
        expect(b, "unavailable");

        b = new ShareBattery();
        b.sample(0, Long.MIN_VALUE, Integer.MIN_VALUE);
        b.sample(60_000, 0, 0);
        expect(b, "unavailable");
        // Some devices return a constant energy reading or expose only one counter.
        b = start();
        b.sample(20_000, 15_000_000_000L, 3_994_000);
        b.sample(70_000, 15_000_000_000L, 3_990_000);
        expect(b, "10.0 mAh over 60 s");
        b = new ShareBattery();
        b.sample(0, 4_000_000_000L, Integer.MIN_VALUE);
        b.sample(30_000, 3_980_000_000L, Integer.MIN_VALUE);
        b.sample(60_000, 3_959_000_000L, Integer.MIN_VALUE);
        expect(b, "41.0 mWh over 60 s");
        b.sample(70_000, Long.MIN_VALUE, Integer.MIN_VALUE);
        expect(b, "unavailable");
        System.out.println("Share battery tests passed");
    }
}
