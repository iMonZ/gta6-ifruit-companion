package com.gta6.ifruit;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

/** Optional second movie. No remote samples enter the live decoder or the original draft. */
final class SourceCopy implements AutoCloseable {
    private final CompanionClient client;
    private final long route;
    private final boolean extended;
    private volatile int seconds;
    private long recordedMs;
    private final String viewer, id = UUID.randomUUID().toString().replace("-", "");
    private final FutureTask<Boolean> start = new FutureTask<>(() -> {
        try (Socket raw = new Socket()) {
            request(raw, "start", "", null);
            return true;
        } catch (IOException failure) {
            seconds = -1;
            throw failure;
        }
    });
    private volatile Socket active;
    private volatile boolean cancelled;
    private boolean consumed, resumable;

    // One writer (the encoder worker). The UI samples these counters instead
    // of enqueuing a main-thread callback for every JPEG.
    static final class Progress {
        private volatile int total, accepted;
        private volatile int retryAt = -1;

        boolean retrying() { return retryAt == accepted; }

        String label() {
            int done = accepted;
            int count = total;
            if (retryAt == done) return "Reconnecting to PC…";
            if (count == 0) return "Getting PC copy…";
            if (done == count) return "Saving PC copy…";
            String prefix = retryAt >= 0 ? "PC copy resumed" : "PC copy";
            return prefix + " · " + (100 * done / count) + "%";
        }
    }

    final Progress progress = new Progress();

    static String recordingLabel(int window, long elapsedMs) {
        if (window < 0) return "Phone only · PC unavailable";
        if (window == 0) return "Checking PC copy…";
        long left = window * 1000L - elapsedMs;
        if (left <= 0) return "Phone only · PC limit reached";
        return "PC copy · " + ((left + 999) / 1000) + " s left";
    }

    // The PC accepts a Stop at the exact deadline. A pending negotiation
    // or failed start is not evidence that the user exceeded the limit.
    static boolean pastLimit(int window, long elapsedMs) {
        return window > 0 && elapsedMs > window * 1000L;
    }

    boolean pastLimit() { return pastLimit(seconds, recordedMs); }

    int windowSeconds() { return seconds; }

    void stopped(long elapsedMs) { recordedMs = elapsedMs; }

    SourceCopy(CompanionClient client, long route, String viewer, boolean extended) {
        this.extended = extended;
        this.client = client;
        this.route = route;
        this.viewer = viewer;
        new Thread(start, "iFruit source request").start();
    }

    private DataInputStream request(Socket raw, String action, String range, String resume) throws IOException {
        HttpWire.Endpoint endpoint = new HttpWire.Endpoint(client.base + "/api/clip/" + action);
        if (!endpoint.pinned() || client.authHeader == null || viewer == null)
            throw new IOException("Secure pairing required");
        Socket socket = endpoint.connect(raw);
        if (extended && "start".equals(action)) range = "X-iFruit-Clip-Seconds: 60\r\n";
        if (resume != null) range += "X-iFruit-Clip-Resume: " + resume + "\r\n";
        String request = "POST " + endpoint.path + " HTTP/1.1\r\nHost: " + endpoint.authority
                + "\r\nAuthorization: " + client.authHeader
                + "\r\nX-iFruit-Viewer: " + viewer + "\r\nX-iFruit-Clip: " + id
                + "\r\nX-iFruit-Route: " + String.format(Locale.US, "%08X", route)
                + "\r\n" + range + "Content-Length: 0\r\nConnection: close\r\n\r\n";
        socket.getOutputStream().write(request.getBytes(StandardCharsets.US_ASCII));
        socket.getOutputStream().flush();
        BufferedInputStream in = new BufferedInputStream(socket.getInputStream(), 65536);
        HttpWire.Response response = HttpWire.readResponse(in);
        if (response.code != ("finish".equals(action) ? 200 : 204))
            throw new IOException("PC copy unavailable");
        // A build 34 relay accepts the start but only knows the 30-second window.
        if ("start".equals(action)) seconds = extended && response.copySeconds == 60 ? 60 : 30;
        if ("ready".equals(resume)) {
            // Older relays ignore the offer and send their usual single-use body.
            resumable = resume.equals(response.copyResume);
        } else if (resume != null && !resume.equals(response.copyResume)) {
            throw new IOException("Wrong PC copy offset");
        }
        return new DataInputStream(response.content(in));
    }

    boolean cancelled() { return cancelled; }

    void cancel() {
        cancelled = true;
        Socket raw = active;
        if (raw != null) try { raw.close(); } catch (IOException ignored) {}
    }

    Frames open(long first, long last, ClipQueue.Anchor anchor) throws Exception {
        if (first < 0 || last - first < 250_000 || !start.get(4, TimeUnit.SECONDS)
                || pastLimit()) throw new IOException("Outside capture window");
        // The first network read can predate Record. Trim a stale leading
        // picture instead of losing an on-time Stop near the limit.
        long from = Math.max(first, last - seconds * 1_000_000L);
        if (last - from < (last - first) * 9 / 10) throw new IOException("Camera clock changed");
        long limit = last;
        String tail = "";
        if (anchor != null && anchor.source >= from) {
            limit = anchor.limit(from, last, seconds);
            if (limit > last) tail = "X-iFruit-Anchor: " + anchor.source + "\r\n"
                    + "X-iFruit-Elapsed-Us: " + anchor.elapsed + "\r\n";
        }
        Socket raw = new Socket();
        active = raw;
        if (cancelled) throw new IOException("Cancelled");
        DataInputStream in = request(raw, "finish",
                "X-iFruit-First: " + from + "\r\nX-iFruit-Last: " + last + "\r\n" + tail, "ready");
        consumed = !resumable;
        return new Frames(in, route, from, last, seconds, limit, resumable ? this::resume : null, progress);
    }

    private DataInputStream resume(int complete) throws IOException {
        try { active.close(); } catch (IOException ignored) {}
        Socket raw = new Socket();
        active = raw;
        if (cancelled) throw new IOException("Cancelled");
        return request(raw, "finish", "", Integer.toString(complete));
    }

    @Override public void close() {
        cancel();
        if (!consumed) new Thread(() -> {
            try (Socket raw = new Socket()) {
                if (start.get(8, TimeUnit.SECONDS)) request(raw, "cancel", "", null);
            } catch (Exception ignored) {
                // The PC also clears on stream close, camera change and expiry.
            }
        }, "iFruit release source").start();
    }

    interface Resume {
        DataInputStream open(int complete) throws IOException;
    }

    static final class Frames {
        private DataInputStream input;
        private Resume retry;
        private final Progress progress;
        private int complete;
        private final long route, first, last, limit;
        private final long began = System.nanoTime();
        private int remaining, budget = 24 << 20;
        private long base = -1, prior = -1;
        private final MjpegStream.Jpeg jpeg = new MjpegStream.Jpeg();
        private final ClipQueue.Sample sample = new ClipQueue.Sample();

        Frames(DataInputStream input, long route, long first, long last) throws IOException {
            this(input, route, first, last, 30);
        }

        Frames(DataInputStream input, long route, long first, long last, int seconds) throws IOException {
            this(input, route, first, last, seconds, last);
        }

        Frames(DataInputStream input, long route, long first, long last, int seconds, long limit)
                throws IOException {
            this(input, route, first, last, seconds, limit, null);
        }

        Frames(DataInputStream input, long route, long first, long last, int seconds, long limit, Resume retry)
                throws IOException {
            this(input, route, first, last, seconds, limit, retry, new Progress());
        }

        Frames(DataInputStream input, long route, long first, long last, int seconds, long limit, Resume retry,
               Progress progress) throws IOException {
            this.progress = progress;
            this.retry = retry;
            this.limit = limit;
            this.input = input;
            this.route = route;
            this.first = first;
            this.last = last;
            try {
                remaining = input.readInt();
            } catch (IOException lost) {
                reconnect(lost);
                remaining = this.input.readInt();
            }
            if (remaining < 2 || remaining > (seconds == 60 ? 1810 : 910)) throw new IOException("Invalid picture count");
            progress.total = remaining;
        }

        private void reconnect(IOException lost) throws IOException {
            if (retry == null || System.nanoTime() - began > 60_000_000_000L) throw lost;
            Resume once = retry;
            retry = null;
            progress.retryAt = complete;
            input = once.open(complete);
        }

        long recoveredUs() { return Math.max(0, prior - last); }

        private int readPicture() throws IOException {
            int length = input.readInt();
            if (length < 46 || length > 96 * 1024 || length > budget) return -1;
            if (jpeg.bytes.length < length) jpeg.bytes = new byte[length];
            input.readFully(jpeg.bytes, 0, length);
            return length;
        }

        ClipQueue.Sample next() throws IOException {
            if (remaining == 0) return null;
            if (System.nanoTime() - began > 60_000_000_000L) throw new IOException("Copy timed out");
            int length;
            try {
                length = readPicture();
            } catch (IOException lost) {
                // Restart at the incomplete picture. Keep the original time base,
                // byte budget, last validated timestamp and transfer deadline.
                reconnect(lost);
                if (input.readInt() != remaining) throw new IOException("Wrong PC copy length");
                length = readPicture();
            }
            if (length < 0) throw new IOException("Invalid picture size");
            budget -= length;
            jpeg.length = length;
            long time = jpeg.publishedUs();
            int[] dims = MjpegStream.readJpegDimensions(jpeg.bytes, length);
            if (jpeg.routeId() != route || time < first || time > limit || time <= prior
                    || dims == null || dims[0] != ClipPolicy.SIDE || dims[1] != ClipPolicy.SIDE * 2
                    || jpeg.bytes[length-2] != (byte)0xff || jpeg.bytes[length-1] != (byte)0xd9)
                throw new IOException("Unexpected camera picture");
            if (base < 0) base = time;
            prior = time;
            // An optional tail cannot compensate for missing original coverage.
            long overlap = Math.min(time, last) - base;
            if (--remaining == 0 && (overlap < 250_000 || overlap < (last - first) * 9 / 10))
                throw new IOException("Incomplete camera span");
            complete++;
            progress.accepted = complete;
            sample.bytes = jpeg.bytes;
            sample.length = length;
            sample.ptsUs = time - base;
            sample.sourceUs = time;
            return sample;
        }
    }
}
