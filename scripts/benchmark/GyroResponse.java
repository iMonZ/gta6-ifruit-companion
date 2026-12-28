package com.gta6.ifruit;

import java.util.Locale;

/** Feed known angular changes into the same per-axis filter the app runs.
 * These are input filter measurements, independent of the screen or game.
 */
public final class GyroResponse {
    private static void run(String test, int hz, double rate, double jitter, double frequency) {
        Handset.Gyro filter = new Handset.Gyro();
        double dt = 1.0 / hz, target = 0, position = 0, lag = 0, tail = 0;
        double peak = 0, squared = 0, inputSquared = 0, error = 0;
        for (int i = 0; i < 3 * hz; ++i) {
            double time = i * dt;
            double noise = jitter * Math.cos(2 * Math.PI * frequency * time);
            double delta = i < 2 * hz ? (rate + noise) * dt : 0;
            target += delta;
            double change = filter.step((float) delta, (float) dt);
            position += change;
            peak = Math.max(peak, Math.abs(change / dt));
            if (i >= hz && i < 2 * hz) {
                double offset = change / dt - rate;
                squared += offset * offset;
                inputSquared += noise * noise;
                error += target - position;
            }
            if (i + 1 == 2 * hz) lag = target - position;
            if (i + 1 == 2 * hz + Math.round(hz * .060)) tail = target - position;
        }
        if (Math.abs(position - target) > 1e-5) throw new AssertionError("Lost net motion");
        System.out.printf(Locale.ROOT, "%s,%d,%.4f,%.4f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f%n",
                test, hz, rate, frequency, Math.sqrt(inputSquared / hz), Math.sqrt(squared / hz),
                rate == 0 ? 0 : 1000 * error / hz / rate, lag, tail, peak);
    }

    public static void main(String[] args) {
        System.out.println("test,hz,pan_rad_s,noise_hz,input_rms,output_rms,lag_ms,stop_rad,tail_rad,peak_rad_s");
        for (int hz : new int[] {50,60,90,120,200}) {
            for (double speed : new double[] {.1, .3, .5, .65, .75, .8, 1.2, -.5})
                run("pan", hz, speed, 0, 0);
            run("threshold", hz, .75, .02, hz * .5);
            for (double hzNoise : new double[] {6, 8, 10, 12}) {
                run("hold", hz, 0, .19, hzNoise);
                run("moving", hz, .3, .19, hzNoise);
                run("moderate", hz, .5, .19, hzNoise);
                run("brisk", hz, .65, .19, hzNoise);
                run("fast", hz, .8, .19, hzNoise);
            }
        }
    }
}
