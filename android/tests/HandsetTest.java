package com.gta6.ifruit;

public class HandsetTest {
    static void check(boolean ok) {
        if (!ok)
            throw new AssertionError();
    }
    static void checkGyroRate(int hz) {
        Handset.Gyro g = new Handset.Gyro();
        float dt = 1f / hz;
        double raw = 0, filtered = 0, angle = 0, previous = 0;
        // Two seconds of 10 Hz tremor, followed by a one-radian pan and settling.
        for (int i = 1; i <= hz * 4; i++) {
            double shake = i <= hz * 3 ? .003 * Math.sin(20 * Math.PI * i / hz) : 0;
            double position = shake + Math.min(1, Math.max(0, (double) i / hz - 2));
            angle += g.step((float) (position - previous), dt);
            previous = position;
            if (i > hz && i <= hz * 2) {
                raw += position * position;
                filtered += angle * angle;
            }
        }
        check(filtered < raw * .09); // Less than 30% of the original RMS movement.
        check(Math.abs(angle - 1) < .0001);
        g.step(.01f, dt);
        check(g.step(.2f, .25f) == 0 && g.step(0, dt) == 0);
    }
    public static void main(String[] args) {
        Handset.Drive route = new Handset.Drive(1550, -90, 20, 3000);
        check(route.distance.equals("1.6 km") && route.direction.equals("Left"));
        check(route.speed.equals("72") && route.description().contains("Direct to waypoint"));
        check(new Handset.Drive(35, 450, 0, 4000).direction.equals("Right"));
        Handset.Drive arrived = new Handset.Drive(34, 180, -1, 100);
        check(arrived.notice.equals("Waypoint reached") && Double.isNaN(arrived.bearing));
        Handset.Drive unknown = new Handset.Drive(201, Double.NaN, 125, 9000);
        check(unknown.speed.equals("—") && unknown.distance.equals("Set a waypoint"));
        check(unknown.lifetime == 3500 && !unknown.description().contains("Direct"));
        check(new Handset.Drive(-1, 45, Double.NaN, -1).lifetime == 0);
        check(Handset.showCall("abc", "abc", 999, 1000, false));
        check(!Handset.showCall("abc", "abc", 1000, 1000, false));
        check(!Handset.showCall("old", "abc", 991, 1000, false));
        check(!Handset.showCall("", "", 991, 1000, false));
        check(!Handset.showCall("abc", "abc", 991, 1000, true));
        // Direction must be relative to the vehicle, with wrap through north.
        check(Handset.direction(359).equals("↑"));
        check(Handset.direction(-90).equals("←"));
        check(Handset.direction(135).equals("↘"));
        check(Handset.direction(Double.NaN).isEmpty());
        check(Handset.yawWeight(1f) == 0 && Handset.yawWeight(-1f) == 0);
        check(Handset.yawWeight(0f) == 1 && Handset.yawWeight(.9f) == 1);
        check(Handset.yawWeight(.98f) > 0 && Handset.yawWeight(.98f) < 1);
        for (int hz : new int[] {50, 60, 90, 120, 200}) checkGyroRate(hz);
        Handset.Gyro g = new Handset.Gyro();
        float sum = 0, shake = 0;
        for (int i = 0; i < 100; i++) {
            float x = g.step((i % 2 == 0 ? 1 : -1) * .002f, .01f);
            shake += Math.abs(x);
            sum += x;
        }
        check(shake < .06 && Math.abs(sum) < .003);
        g.reset();
        sum = 0;
        for (int i = 0; i < 80; i++) sum += g.step(i < 30 ? .02f : 0f, .01f);
        check(Math.abs(sum - .60f) < .002f);
        g.reset();
        check(g.step(0, .01f) == 0);
        check(g.step(Float.NaN, .01f) == 0);
        Handset.Dedup seen = new Handset.Dedup();
        check(seen.first(3, 100));
        check(!seen.first(3, 900));
        check(seen.first(4, 910));
        check(!seen.first(3, 950));
        check(!seen.first(3, 10400));
        check(!seen.first(3, 19300));
        check(seen.first(3, 30000));
        check(!seen.first(0, 12001));
        check(!Handset.validIcon("../../secret"));
        check(!Handset.validIcon("0000000000000000"));
        check(Handset.validIcon("abcd1234000feb10"));
        System.out.println("Handset tests passed");
    }
}
