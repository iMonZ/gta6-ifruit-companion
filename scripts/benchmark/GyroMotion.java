package com.gta6.ifruit;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.Locale;

/** Replay one MotionTrial CSV through the Handset class on the classpath.
 * Output only aggregate statistics. No raw sensor data leaves stdin.
 */
public final class GyroMotion {
    private static final class Window {
        final String name;
        int samples;
        double duration, energy, path;

        Window(String name) { this.name = name; }

        void add(double dt, double x, double y) {
            ++samples;
            duration += dt;
            energy += (x * x + y * y) / dt;
            path += Math.hypot(x, y);
        }

        void print() {
            if (samples == 0) throw new IllegalArgumentException("No samples for " + name);
            System.out.printf(Locale.ROOT, "%s,%d,%.4f,%.6f,%.4f%n", name, samples, duration,
                    Math.sqrt(energy / duration), Math.toDegrees(path));
        }
    }

    private static boolean lateHold(double t) {
        for (int end : new int[] {6, 10, 14, 17, 20, 24, 29})
            if (t >= end - .75 && t < end - .1) return true;
        return false;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !("raw".equals(args[0]) || "verify".equals(args[0]) || "replay".equals(args[0])))
            throw new IllegalArgumentException("Use raw, verify or replay");
        boolean raw = args[0].equals("raw"), verify = args[0].equals("verify");
        BufferedReader input = new BufferedReader(new InputStreamReader(System.in, "UTF-8"));
        if (!"elapsed_ns,delivery_ns,dt_ns,dx,dy,weight,filtered_x,filtered_y,cue".equals(input.readLine()))
            throw new IllegalArgumentException("Expected MotionTrial CSV");
        Handset.Gyro x = new Handset.Gyro(), y = new Handset.Gyro();
        Window holds = new Window("long_holds"), ends = new Window("late_holds"),
                turns = new Window("turns"), all = new Window("after_countdown");
        double errorX = 0, errorY = 0, max = 0;
        long last = 0;
        int count = 0;
        for (String line; (line = input.readLine()) != null;) {
            String[] fields = line.split(",");
            if (fields.length != 9) throw new IllegalArgumentException("Invalid sample");
            long ns = Long.parseLong(fields[0]), interval = Long.parseLong(fields[2]);
            float dx = Float.parseFloat(fields[3]), dy = Float.parseFloat(fields[4]);
            float weight = Float.parseFloat(fields[5]);
            float rx = Float.parseFloat(fields[6]), ry = Float.parseFloat(fields[7]);
            double t = ns * 1e-9, dt = interval * 1e-9;
            float step = interval * 1e-9f;
            if (ns <= last || (last > 0 && interval != ns - last) || (last == 0 && t > .5)
                    || !(step > 0 && step < .2f && Math.abs(dx) <= .7f && Math.abs(dy) <= .7f)
                    || !(weight >= 0 && weight <= 1) || !Float.isFinite(rx) || !Float.isFinite(ry))
                throw new IllegalArgumentException("Discontinuous or invalid sample " + count);
            last = ns;
            ++count;
            float sx = dx * weight;
            float a = raw ? sx : x.step(sx, step), b = raw ? dy : y.step(dy, step);
            if (!Float.isFinite(a) || !Float.isFinite(b)
                    || (verify && (Math.abs(a - rx) > 1e-7 || Math.abs(b - ry) > 1e-7)))
                throw new AssertionError("Replay mismatch at sample " + count);
            errorX += (double) a - rx;
            errorY += (double) b - ry;
            max = Math.max(max, Math.hypot(errorX, errorY));
            if ((t >= 3.5 && t < 5.85) || (t >= 27.25 && t < 28.85)) holds.add(dt, a, b);
            if (lateHold(t)) ends.add(dt, a, b);
            if (t >= 3) {
                all.add(dt, a, b);
                if (Math.hypot(sx, dy) > .4 * dt) turns.add(dt, a, b);
            }
        }
        if (last < 28_850_000_000L || last > 29_200_000_000L)
            throw new IllegalArgumentException("Incomplete trial");
        System.out.printf(Locale.ROOT, "samples,%d,max_offset_from_trial_deg,%.6f%n", count, Math.toDegrees(max));
        System.out.println("window,samples,seconds,rms_rad_s,path_deg");
        holds.print();
        ends.print();
        turns.print();
        all.print();
    }
}
