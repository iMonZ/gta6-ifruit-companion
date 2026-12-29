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
    static void checkSmallMotion(int hz) {
        float dt = 1f / hz;
        Handset.Gyro gyro = new Handset.Gyro();
        double squared = 0, remaining = 0;
        for (int i = 0; i < 2 * hz; ++i) {
            float delta = (float) (.05 * Math.sin(12 * Math.PI * i / hz) * dt);
            float out = gyro.step(delta, dt);
            remaining += delta - out;
            if (i >= hz) squared += (out / dt) * (out / dt);
        }
        check(Math.sqrt(squared / hz) < .005);
        for (int i = 0; i < hz; ++i) remaining -= gyro.step(0, dt);
        check(Math.abs(remaining) < .00001);

        // Moving from small alternating changes into a deliberate turn
        // must not add stored angle on top of the new peak speed.
        gyro.reset();
        remaining = 0;
        for (int i = 0; i < 3 * hz; ++i) {
            float rate = i < hz ? (i % 2 == 0 ? .035f : .005f) : i < 2 * hz ? .12f : 0;
            float move = gyro.step(rate * dt, dt);
            check(Math.abs(move / dt) <= .12001f);
            remaining += rate * dt - move;
        }
        check(Math.abs(remaining) < .00001);

        // A very slow intentional adjustment must still start immediately.
        for (float rate : new float[] {-.09f, -.02f, .02f, .09f}) {
            gyro.reset();
            double angle = 0;
            for (int i = 0; i < hz; ++i) {
                float move = gyro.step(rate * dt, dt);
                check(move / (rate * dt) > 0 && move / (rate * dt) <= 1.001f);
                angle += move;
            }
            check(angle / rate > .920);
            for (int i = 0; i < hz; ++i) angle += gyro.step(0, dt);
            check(Math.abs(angle - rate) < .00001);
        }
        gyro.step(.04f * dt, dt);
        gyro.step(-.04f * dt, dt);
        check(gyro.step(0, .21f) == 0 && gyro.step(0, dt) == 0);
    }
    static void checkPanTransitions(int hz) {
        float dt = 1f / hz;
        Handset.Gyro gyro = new Handset.Gyro();
        // Crossing the old .75 rad/s cutoff must not amplify speed changes.
        for (int i = 0; i < hz * 2; i++) {
            float delta = (i % 2 == 0 ? .77f : .73f) * dt;
            float speed = gyro.step(delta, dt) / dt;
            if (i >= hz) check(Math.abs(speed - .75f) < .025f);
        }
        gyro.reset();
        double position = 0;
        for (int i = 0; i < hz; i++) position += gyro.step(.5f * dt, dt);
        check(position > .5 - .5 * .050 && position <= .50001);
        for (int i = 0; i < hz; i++) position += gyro.step(0, dt);
        check(Math.abs(position - .5) < .00001);
        for (float rate : new float[] {.5f, -.5f, .65f, -.65f, .75f, -.75f}) {
            gyro.reset();
            double total = 0;
            for (int i = 0; i < hz; ++i) {
                float move = gyro.step(rate * dt, dt);
                check(move / (rate * dt) >= 0 && move / (rate * dt) <= 1.061f);
                total += move;
            }
            for (int i = 0; i < hz; ++i) total += gyro.step(0, dt);
            check(Math.abs(total - rate) < .00001);
        }
        gyro.reset();
        double squared = 0;
        for (int i = 0; i < hz * 2; ++i) {
            double rate = .3 + .19 * Math.cos(20 * Math.PI * i / hz);
            double error = gyro.step((float) rate * dt, dt) / dt - .3;
            if (i >= hz) squared += error * error;
        }
        check(Math.sqrt(squared / hz) < .024);
        // A pause drops both paths and the velocity estimate.
        gyro.step(1.2f * dt, dt);
        gyro.step(.2f * dt, dt);
        check(gyro.step(.1f, .3f) == 0 && gyro.step(0, dt) == 0);
        check(gyro.step(.3f * dt, dt) == new Handset.Gyro().step(.3f * dt, dt));
    }
    static void checkPanTremor(int hz) {
        Handset.Gyro gyro = new Handset.Gyro();
        float dt = 1f / hz;
        for (double pan : new double[] {.5, -.5, .65, -.65}) {
            for (int frequency : new int[] {6, 8, 10, 12}) {
                gyro.reset();
                double squared = 0, position = 0;
                for (int i = 0; i < 2 * hz; ++i) {
                    double rate = pan + .19 * Math.cos(2 * Math.PI * frequency * i / hz);
                    float move = gyro.step((float) (rate * dt), dt);
                    double error = move / dt - pan;
                    if (i >= hz) squared += error * error;
                    position += move;
                }
                check(Math.sqrt(squared / hz) < (Math.abs(pan) == .5 ? .055 : .08));
                for (int i = 0; i < hz; ++i) position += gyro.step(0, dt);
                check(Math.abs(position - 2 * pan) < .00001);
            }
        }
        // Short pans and quick reversals still have to track the requested angle.
        for (float rate : new float[] {.5f, .65f, 1.2f}) {
            gyro.reset();
            double target = 0, actual = 0;
            for (int i = 0; i < hz / 4; ++i) {
                target += rate * dt;
                actual += gyro.step(rate * dt, dt);
            }
            double delay = (target - actual) / rate;
            check(delay >= 0 && delay < (rate == .5f ? .052 : .025));
            for (int i = 0; i < hz / 4; ++i) actual += gyro.step(-rate * dt, dt);
            for (int i = 0; i < hz; ++i) actual += gyro.step(0, dt);
            check(Math.abs(actual) < .00001);
        }
    }
    static void checkUnevenPan() {
        Handset.Gyro gyro = new Handset.Gyro();
        // Strong 6 Hz shake should not repeatedly switch into a fast turn.
        for (int hz : new int[] {47, 52, 90, 120}) {
            gyro.reset();
            double t = 0, squared = 0, span = 0, remaining = 0;
            for (int i = 0; i < 4 * hz; ++i) {
                float dt = (i % 2 == 0 ? 1.08f : .92f) / hz;
                double end = t + dt;
                double w = 12 * Math.PI;
                double move = i < 3 * hz ? .3 * dt + .4 * (Math.sin(w * end) - Math.sin(w * t)) / w : 0;
                float out = gyro.step((float) move, dt);
                if (i >= hz && i < 3 * hz) {
                    double error = out / dt - .3;
                    squared += error * error * dt;
                    span += dt;
                }
                remaining += move - out;
                t = end;
            }
            check(Math.sqrt(squared / span) < .13 && Math.abs(remaining) < .00001);
        }
    }
    public static void main(String[] args) {
        checkUnevenPan();
        Handset.Drive.Display direct = new Handset.Drive.Display(new Handset.Drive(1550, -90, 20, 3000), false);
        check(direct.distance.equals("1.6 km") && direct.detail.equals("Left")
                && direct.heading.equals("Direct to pin") && direct.symbol == Handset.Drive.Display.Symbol.BEARING);
        check(direct.speed.equals("72") && direct.description.contains("Direct to waypoint"));
        check(new Handset.Drive.Display(new Handset.Drive(35, 450, 0, 4000), false).detail.equals("Right"));
        Handset.Drive.Display arrived = new Handset.Drive.Display(new Handset.Drive(34, 180, -1, 100), false);
        check(arrived.notice.equals("Waypoint reached") && Double.isNaN(arrived.bearing));
        Handset.Drive legacy = new Handset.Drive(201, Double.NaN, 125, 9000);
        Handset.Drive.Display unknown = new Handset.Drive.Display(legacy, false);
        check(unknown.speed.equals("—") && unknown.distance.equals("Set a waypoint"));
        check(legacy.lifetime == 3500 && !unknown.description.contains("Direct"));
        Handset.Drive turn = new Handset.Drive(20, 30, 5, 2000, 20, 1610, "left", 90);
        Handset.Drive.Display metric = new Handset.Drive.Display(turn, false);
        check(metric.notice.equals("Turn left in 90 m · 1.6 km remaining") && metric.bearing == -90);
        check(metric.heading.equals("Turn left") && metric.detail.equals("1.6 km remaining")
                && metric.symbol == Handset.Drive.Display.Symbol.TURN);
        check(arrived.symbol == Handset.Drive.Display.Symbol.ARRIVED && arrived.detail.equals("Within 35 m"));
        check(unknown.symbol == Handset.Drive.Display.Symbol.PIN && unknown.units.equals("km/h"));
        Handset.Drive.Display keep = new Handset.Drive.Display(
                new Handset.Drive(120, 45, 0, 3000, 12, 240, "keep_right", 42), false);
        check(keep.symbol == Handset.Drive.Display.Symbol.KEEP && keep.bearing == 45);
        Handset.Drive.Display back = new Handset.Drive.Display(
                new Handset.Drive(120, 180, 0, 3000, 12, 240, "u_turn", 42), false);
        check(back.symbol == Handset.Drive.Display.Symbol.U_TURN && back.bearing == 180);
        check(metric.speed.equals("72") && metric.units.equals("km/h"));
        Handset.Drive.Display imperial = new Handset.Drive.Display(turn, true);
        check(imperial.notice.equals("Turn left in 295 ft · 1.00 mi remaining"));
        check(imperial.speed.equals("45") && imperial.units.equals("mph"));
        Handset.Drive bad = new Handset.Drive(250, 30, 5, 2000, Double.NaN, 620, "right", 750);
        Handset.Drive.Display noTurn = new Handset.Drive.Display(bad, false);
        check(noTurn.heading.equals("Follow route") && Double.isNaN(noTurn.bearing));
        check(noTurn.speed.equals("18") && noTurn.units.equals("Est. km/h"));
        check(new Handset.Drive.Display(new Handset.Drive(250, 30, 5, 2000, 1, 600, "bogus", 15), false)
                .heading.equals("Follow route"));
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
        for (int hz : new int[] {50, 60, 90, 120, 200}) {
            checkGyroRate(hz);
            checkSmallMotion(hz);
            checkPanTransitions(hz);
            checkPanTremor(hz);
        }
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
