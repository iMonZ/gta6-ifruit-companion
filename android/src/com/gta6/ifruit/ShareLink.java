package com.gta6.ifruit;

import android.content.Context;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.net.Socket;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

/** Pinned TLS with bounded, ordered uploads. No replay, redirects, or cleartext fallback. */
final class ShareLink {
    private final String session = UUID.randomUUID().toString().replace("-", "");
    private final String headers;
    final boolean avc;
    private final HttpWire.Endpoint endpoint;
    private final Socket raw = new Socket();
    private final AtomicBoolean stopped = new AtomicBoolean();
    private final ShareWire wire;

    static boolean ready(Context c) {
        String host = Config.host(c);
        return host.startsWith("https://") && !Config.certificate(c, host).isEmpty()
                && !Config.legacyQuery(c) && Config.configured(c);
    }

    ShareLink(Context c) throws IOException {
        if (!ready(c)) throw new IOException("Pair using the Android tile first");
        endpoint = new HttpWire.Endpoint(Config.host(c));
        headers = " HTTP/1.1\r\nHost: " + endpoint.authority + "\r\nAuthorization: "
                + CompanionClient.bearerHeader(Config.token(c), Config.pin(c))
                + "\r\nX-iFruit-Share: " + session + "\r\nContent-Type: ";
        try {
            Socket connected = endpoint.connect(raw);
            // Coalesce request headers and typical access units in one TLS write.
            wire = new ShareWire(headers, new BufferedInputStream(connected.getInputStream()),
                    new BufferedOutputStream(connected.getOutputStream(), 64 * 1024));
            avc = wire.post("start", null, android.os.SystemClock.elapsedRealtime()).avc
                    && c.getSharedPreferences("ifruit", Context.MODE_PRIVATE).getBoolean("share_avc", true);
        } catch (IOException | RuntimeException e) {
            raw.close();
            throw e;
        }
    }

    boolean takeSync() {
        return wire.takeSync();
    }

    boolean sendAvc(byte[] frame, long capturedMs) throws IOException {
        if (stopped.get()) throw new IOException("Sharing ended");
        return wire.video(frame, capturedMs);
    }

    boolean drain() throws IOException {
        return wire.drain();
    }

    void send(byte[] jpeg) throws IOException {
        if (stopped.get()) throw new IOException("Sharing ended");
        wire.post("frame", jpeg);
    }

    void close() {
        if (!stopped.compareAndSet(false, true)) return;
        try { raw.close(); } catch (IOException ignored) {}
        // A write can be blocked while Stop is pressed. A separate socket
        // cancels the same session. The host lease also expires on link loss.
        try (Socket stop = new Socket(); Socket tls = endpoint.connect(stop)) {
            new ShareWire(headers, tls.getInputStream(), tls.getOutputStream()).post("stop", null);
        } catch (IOException ignored) {}
    }
}
