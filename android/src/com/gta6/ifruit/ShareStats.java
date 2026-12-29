package com.gta6.ifruit;

import java.util.Arrays;
import java.util.Locale;

/** Numeric measurements from one grant. No frames, endpoints, or credentials. */
final class ShareStats {
    enum Path {
        JPEG("JPEG over TLS"), TCP("H.264 over TLS"), UDP("H.264 over encrypted UDP");

        final String label;
        Path(String label) { this.label = label; }
    }

    static final int WINDOW = 256;
    private static final class Series {
        final long[] recent = new long[WINDOW];
        int count, slow;
        long peak;
        void add(long nanos) {
            if (nanos < 0) return;
            recent[count++ % WINDOW] = nanos;
            if (nanos > 250_000_000L) slow++;
            peak = Math.max(peak, nanos);
        }
        long[] copy() { return Arrays.copyOf(recent, Math.min(count, WINDOW)); }
    }

    private static final class Totals {
        final int count, slow;
        final long peak;
        Totals(Series series) {
            count = series.count;
            slow = series.slow;
            peak = series.peak;
        }
    }

    // Cumulative values restart on each new UDP socket. A later authenticated
    // reply covers intermediate lost ACKs without counting any interval twice.
    static final class Burst {
        private int intervals, slow, peakUS;

        void update(ShareStats stats, long sequence, int count, int delayed, int peak,
                    int captureMS, int inputUS, int localUS) {
            if (count <= intervals || count >= sequence || delayed < slow
                    || delayed - slow > count - intervals || peak < peakUS
                    || (delayed > 0) != (peak > 250_000)
                    || captureMS < 0 || inputUS < 0 || localUS < 0) return;
            stats.delivery(count - intervals, delayed - slow, peak, captureMS, inputUS, localUS);
            intervals = count;
            slow = delayed;
            peakUS = peak;
        }
    }

    private int intervals, delayed, peakUS, captureMS, inputUS, localUS;

    private synchronized void delivery(int count, int slow, int peak, int capture,
                                       int input, int local) {
        if (stopped) return;
        if (intervals == 0 || peak > peakUS) {
            peakUS = peak;
            captureMS = capture;
            inputUS = input;
            localUS = local;
        }
        intervals += count;
        delayed += slow;
    }

    private static final class Delivery {
        final int count, slow, peakUS, captureMS, inputUS, localUS;

        Delivery(ShareStats stats) {
            count = stats.intervals;
            slow = stats.delayed;
            peakUS = stats.peakUS;
            captureMS = stats.captureMS;
            inputUS = stats.inputUS;
            localUS = stats.localUS;
        }

        void appendTo(StringBuilder text) {
            if (count == 0) return;
            text.append(String.format(Locale.US,
                    "\n\nGame response gaps · UDP\n%d of %d over 250 ms · %.1f ms max"
                    + "\nAt the longest gap\nCapture gap %d ms · Relay input gap %.1f ms"
                    + "\nAssembly to game reply %.1f ms"
                    + "\nMeasured within video bursts through the latest received report.",
                    slow, count, peakUS / 1000.0, captureMS, inputUS / 1000.0, localUS / 1000.0));
        }
    }

    private final Series encode = new Series();
    private final Series[] feedback = {new Series(), new Series(), new Series()};
    private final int[] sent = new int[Path.values().length];
    private Path latest;
    private long first, bytes;
    private int refreshes, queueRecoveries, switches;
    private Fallback lastFallback;

    enum Fallback {
        QUEUE("Send queue full"), SEND("Send error"), FEEDBACK("Feedback stalled or unavailable"),
        GAPS("Repeated delivery gaps");

        final String label;
        Fallback(String label) { this.label = label; }
    }

    synchronized void queueRecovered() { if (!stopped) queueRecoveries++; }

    synchronized void fallback(Fallback why) {
        if (stopped) return;
        switches++;
        lastFallback = why;
    }
    private boolean stopped;
    private long end;
    private String battery;

    synchronized void encoded(long nanos) {
        if (!stopped) encode.add(nanos);
    }

    synchronized void sent(Path path, int size, long start) {
        if (stopped || size <= 0) return;
        if (latest == null) first = start;
        latest = path;
        sent[path.ordinal()]++;
        bytes += size;
    }

    synchronized void reply(Path path, long elapsed, boolean refresh) {
        if (stopped) return;
        if (refresh) refreshes++;
        else feedback[path.ordinal()].add(elapsed);
    }

    synchronized void stop(long now, String battery) {
        if (stopped) return;
        stopped = true;
        end = now;
        this.battery = battery;
    }

    // Copy under the lock, then sort and format on the UI thread. A display
    // request must never hold up the next packet while formatting a number.
    synchronized Snapshot snapshot(long now) {
        long[][] samples = new long[feedback.length][];
        Totals[] totals = new Totals[feedback.length];
        for (int i = 0; i < samples.length; i++) {
            samples[i] = feedback[i].copy();
            totals[i] = new Totals(feedback[i]);
        }
        return new Snapshot(latest, sent.clone(), bytes, refreshes,
                latest == null ? 0 : Math.max(0, (stopped ? end : now) - first),
                encode.copy(), samples, totals, new Delivery(this), battery, queueRecoveries, switches, lastFallback);
    }

    static final class Snapshot {
        final Path latest;
        final int[] sent;
        final long bytes, duration;
        final int refreshes;
        final long[] encode;
        final long[][] feedback;
        private final Totals[] totals;
        private final Delivery delivery;
        final String battery;
        final int queueRecoveries, switches;
        final Fallback lastFallback;

        Snapshot(Path latest, int[] sent, long bytes, int refreshes, long duration,
                long[] encode, long[][] feedback, Totals[] totals, Delivery delivery, String battery,
                int queueRecoveries, int switches, Fallback lastFallback) {
            this.queueRecoveries = queueRecoveries;
            this.switches = switches;
            this.lastFallback = lastFallback;
            this.latest = latest;
            this.sent = sent;
            this.bytes = bytes;
            this.refreshes = refreshes;
            this.duration = duration;
            this.encode = encode;
            this.feedback = feedback;
            this.totals = totals;
            this.delivery = delivery;
            this.battery = battery;
        }

        private static String timing(long[] values) {
            if (values.length == 0) return "No samples";
            Arrays.sort(values);
            int n = values.length;
            double median = (values[(n - 1) / 2] + (double)values[n / 2]) / 2;
            long p95 = values[(95 * n + 99) / 100 - 1];
            return String.format(Locale.US, "%.1f ms median · %.1f ms p95\n%d samples",
                    median / 1e6, p95 / 1e6, n);
        }

        String report() {
            if (latest == null) return "No picture has been sent yet.";
            StringBuilder text = new StringBuilder("Last picture\n").append(latest.label);
            if (duration >= 1_000_000_000L) {
                text.append(String.format(Locale.US, "\n%.2f Mbit/s average payload over %.1f s",
                        bytes * 8000.0 / duration, duration / 1e9));
            }
            if (battery != null) text.append("\n\nWhole phone battery\n").append(battery);
            if (encode.length > 0) text.append("\n\nH.264 encoder\n").append(timing(encode));
            for (Path path : Path.values()) {
                int i = path.ordinal();
                if (sent[i] == 0) continue;
                text.append("\n\n").append(path.label).append("\n").append(sent[i])
                        .append(" sent · Relay feedback\n").append(timing(feedback[i]));
                Totals all = totals[i];
                if (all.count > 0) text.append(String.format(Locale.US,
                        "\nSession · %d of %d over 250 ms · %.1f ms max",
                        all.slow, all.count, all.peak / 1e6));
            }
            delivery.appendTo(text);
            if (queueRecoveries > 0)
                text.append("\n\nUDP packets sent after a brief wait · ").append(queueRecoveries);
            if (switches > 0)
                text.append("\n\nUDP to TCP switches · ").append(switches)
                        .append("\nLast reason · ").append(lastFallback.label);
            text.append("\n\nRefresh replies received · ").append(refreshes);
            return text.append("\n\nFeedback runs from the start of a picture upload until the phone "
                    + "reads its acceptance. This includes waiting to check replies. Display time is unknown."
                    + "\n\nMedian and p95 use up to the last " + WINDOW + " samples per measurement. "
                    + "95% of samples took at most the p95 time. Totals cover the session.").toString();
        }
    }
}
