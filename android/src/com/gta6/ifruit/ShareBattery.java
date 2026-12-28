package com.gta6.ifruit;

import java.util.Locale;

/** Main-thread session totals. Never combine charge and voltage on multi-cell phones. */
final class ShareBattery {
    private static final class Counter {
        long first, last;
        int drops;
        boolean invalid;

        void add(long value) {
            // Unsupported, reset or recalibrated gauges cannot measure this session.
            if (value <= 0 || (value > last && last != 0)) invalid = true;
            if (first == 0) first = value;
            if (value < last) drops++;
            last = value;
        }

        boolean ready() { return !invalid && drops >= 2; }
    }

    private final Counter energy = new Counter(), charge = new Counter();
    private long start = -1, end;
    private boolean powered, unknown;

    void powered() { powered = true; }
    void unknown() { unknown = true; }

    void sample(long elapsedMs, long nanoWh, int microAh) {
        if (start == -1) start = elapsedMs;
        end = elapsedMs;
        energy.add(nanoWh);
        charge.add(microAh);
    }

    String report() {
        if (powered) return "Phone used external power. Unplug before starting a new share.";
        if (unknown || start < 0 || (energy.invalid && charge.invalid))
            return "Battery reading unavailable for this session.";
        if (end - start < 60_000) return "Share for at least one minute on battery.";
        if (!energy.ready() && !charge.ready()) return "Too few battery changes. Try a longer session.";
        boolean wh = energy.ready();
        Counter counter = wh ? energy : charge;
        return String.format(Locale.US, "About %.1f %s over %.0f s. Includes the screen and other apps.",
                (counter.first - counter.last) / (wh ? 1e6 : 1e3), wh ? "mWh" : "mAh",
                (end - start) / 1000.0);
    }
}
