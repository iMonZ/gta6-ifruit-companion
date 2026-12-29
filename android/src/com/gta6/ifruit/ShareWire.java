package com.gta6.ifruit;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;

/** One ordered TLS stream. A UDP heartbeat can run alongside datagram video. */
final class ShareWire {
    static final int LIMIT = 512 * 1024;
    private final String headers;
    private final InputStream input;
    private final OutputStream output;
    private boolean outstanding, sync;
    private FutureTask<Void> heartbeat;
    private long started, pendingStart;
    final ShareStats stats;

    // The projection worker owns this object. Lend the stream exclusively
    // to one heartbeat until its response arrives. Never overlap TLS calls
    // or let a stalled socket create a queue of keepalives.
    void keepAlive() throws IOException {
        if (outstanding || heartbeat != null) throw new IOException("TLS stream busy");
        started = System.nanoTime();
        heartbeat = new FutureTask<>(() -> {
            write("frame", null, 0, false);
            read(false);
            return null;
        });
        new Thread(heartbeat, "iFruit UDP keepalive").start();
    }

    boolean pollHeartbeat() throws IOException {
        if (heartbeat == null) return true;
        if (!heartbeat.isDone()) {
            if (System.nanoTime() - started >= 3_500_000_000L)
                throw new IOException("Sharing heartbeat timed out");
            return false;
        }
        finishHeartbeat();
        return true;
    }

    private void finishHeartbeat() throws IOException {
        if (heartbeat == null) return;
        try {
            heartbeat.get(3500, java.util.concurrent.TimeUnit.MILLISECONDS);
            heartbeat = null;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Sharing interrupted", interrupted);
        } catch (ExecutionException | java.util.concurrent.TimeoutException failure) {
            throw new IOException("Sharing heartbeat failed", failure);
        }
    }

    ShareWire(String headers, InputStream input, OutputStream output) {
        this(headers, input, output, new ShareStats());
    }

    ShareWire(String headers, InputStream input, OutputStream output, ShareStats stats) {
        this.stats = stats;
        this.headers = headers;
        this.input = input;
        this.output = output;
    }

    private void write(String action, byte[] data, long stamp, boolean offer) throws IOException {
        int n = data == null ? 0 : data.length;
        if (n > LIMIT) throw new IOException("Frame too large");
        output.write(("POST /api/share/" + action + headers
                + ("avc".equals(action) ? "video/avc" : "image/jpeg")
                + (offer ? "\r\nX-iFruit-Datagram: 1\r\nX-iFruit-Delivery: 1" : "")
                + (stamp > 0 ? "\r\nX-iFruit-Frame-Ms: " + stamp : "")
                + "\r\nContent-Length: " + n + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
        if (n > 0) output.write(data);
        output.flush();
    }

    private HttpWire.Response read(boolean video) throws IOException {
        HttpWire.Response response = HttpWire.readResponse(input);
        if (response.code == 204) return response;
        if (video && response.code == 422 && !response.closeAfter) {
            response.readBody(input);
            return response;
        }
        throw new IOException("Android tile unavailable");
    }

    boolean drain() throws IOException {
        finishHeartbeat();
        if (!outstanding) return true;
        outstanding = false;
        HttpWire.Response response = read(true);
        sync = response.requestSync;
        if (response.code == 204)
            stats.reply(ShareStats.Path.TCP, System.nanoTime() - pendingStart, sync);
        return response.code == 204;
    }

    boolean takeSync() {
        boolean requested = sync;
        sync = false;
        return requested;
    }

    String offer() throws IOException {
        finishHeartbeat();
        if (outstanding) throw new IOException("Pending TCP video");
        write("frame", null, 0, true);
        return read(false).datagram;
    }

    boolean video(byte[] frame, long stamp) throws IOException {
        finishHeartbeat();
        // Let the next picture go out before waiting for its predecessor's
        // reply. A third request cannot pass until the oldest is confirmed.
        long start = System.nanoTime();
        write("avc", frame, stamp, false);
        stats.sent(ShareStats.Path.TCP, frame.length, start);
        boolean accepted = drain();
        pendingStart = start;
        outstanding = true;
        if (accepted) return true;
        // A P picture after a rejected picture may also fail. Consume both
        // responses before the JPEG reset. Never retry a partial upload.
        drain();
        return false;
    }

    HttpWire.Response post(String action, byte[] jpeg) throws IOException {
        return post(action, jpeg, 0);
    }

    HttpWire.Response post(String action, byte[] jpeg, long stamp) throws IOException {
        drain();
        sync = false;
        long start = System.nanoTime();
        write(action, jpeg, stamp, false);
        if (jpeg == null) return read(false); // Setup and heartbeats are not pictures.
        stats.sent(ShareStats.Path.JPEG, jpeg.length, start);
        HttpWire.Response response = read(false);
        stats.reply(ShareStats.Path.JPEG, System.nanoTime() - start, false);
        return response;
    }
}
