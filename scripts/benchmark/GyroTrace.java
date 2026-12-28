package com.gta6.ifruit;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Locale;

/** Replay relative yaw samples with a known pan and a sinusoidal disturbance.
 * Reads only elapsed seconds and relative rotation in radians from stdin.
 */
public final class GyroTrace {
    private static final class Sample {
        final float dt, yaw;

        Sample(String line) {
            String[] fields = line.trim().split("\\s+");
            if (fields.length != 2) throw new IllegalArgumentException("Expected dt and yaw");
            dt = Float.parseFloat(fields[0]);
            yaw = Float.parseFloat(fields[1]);
            if (!(dt > 0 && dt < .2f) || !Float.isFinite(yaw) || Math.abs(yaw) > .7f)
                throw new IllegalArgumentException("Use one continuous trace without gaps");
        }
    }

    private static void run(ArrayList<Sample> trace, double rate, int frequency, double amplitude) {
        Handset.Gyro gyro = new Handset.Gyro();
        int windows = 0, index = 0;
        double squared = 0, duration = 0, worst = 0;
        while (index < trace.size()) {
            gyro.reset();
            double t = 0, energy = 0, span = 0, remaining = 0;
            double direction = windows % 2 == 0 ? 1 : -1;
            double omega = 2 * Math.PI * frequency;
            double phase = windows * Math.PI / 4;
            while (t < 3 && index < trace.size()) {
                Sample sample = trace.get(index++);
                double dt = sample.dt;
                double delta = 0;
                if (t < 2) {
                    delta = sample.yaw + direction * rate * dt;
                    if (frequency != 0) {
                        delta += amplitude / omega * (Math.sin(omega * (t + dt) + phase)
                                - Math.sin(omega * t + phase));
                    }
                }
                double out = gyro.step((float) delta, sample.dt);
                if (t >= 1 && t < 2) {
                    double error = out / dt - direction * rate;
                    energy += dt * error * error;
                    span += dt;
                }
                remaining += delta - out;
                t += dt;
            }
            if (t >= 3) {
                ++windows;
                squared += energy;
                duration += span;
                worst = Math.max(worst, Math.abs(remaining));
            }
        }
        if (windows < 2 || !Double.isFinite(worst) || worst > .00001)
            throw new AssertionError("Short trace or lost motion");
        System.out.printf(Locale.ROOT, "%.2f,%d,%.2f,%d,%.6f,%.9f%n", rate, frequency,
                amplitude, windows, Math.sqrt(squared / duration), worst);
    }

    public static void main(String[] args) throws IOException {
        ArrayList<Sample> trace = new ArrayList<>();
        try (BufferedReader input = new BufferedReader(new InputStreamReader(System.in))) {
            for (String line; (line = input.readLine()) != null; ) trace.add(new Sample(line));
        }
        System.out.println("pan_rad_s,noise_hz,amplitude_rad_s,windows,output_rms,worst_final_rad");
        run(trace, 0, 0, 0);
        for (double rate : new double[] {.3, .5, .65, .8}) {
            run(trace, rate, 0, 0);
            for (int frequency : new int[] {6, 8, 10, 12}) {
                for (double amplitude : new double[] {.1, .19, .3, .4})
                    run(trace, rate, frequency, amplitude);
            }
        }
    }
}
