package com.gta6.ifruit;

import android.content.Context;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.net.Socket;
import java.net.InetSocketAddress;
import java.security.GeneralSecurityException;
import android.os.SystemClock;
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
    private volatile ShareDatagram udp;
    private boolean tryUdp, decoderRejected;
    private long keepAlive;
    static final class SwitchToTcp extends IOException {}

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
            tryUdp = c.getSharedPreferences("ifruit", Context.MODE_PRIVATE).getBoolean("share_udp", false);
            avc = wire.post("start", null, android.os.SystemClock.elapsedRealtime()).avc
                    && c.getSharedPreferences("ifruit", Context.MODE_PRIVATE).getBoolean("share_avc", true);
        } catch (IOException | RuntimeException e) {
            raw.close();
            throw e;
        }
    }

    // Open lazily after motion detection. Old relays answer a heartbeat
    // without an offer, so the normal pinned connection remains usable.
    void beginMotion() throws IOException {
        if (!tryUdp) return;
        String keys = wire.offer();
        try {
            ShareDatagram candidate = ShareDatagram.connect(
                    new InetSocketAddress(raw.getInetAddress(), raw.getPort()), keys);
            udp = candidate;
            if (stopped.get()) candidate.close();
            keepAlive = SystemClock.elapsedRealtime();
            android.util.Log.i("iFruitShare", "Encrypted UDP active");
        } catch (IOException | GeneralSecurityException | RuntimeException unavailable) {
            disableUdp();
        }
    }

    private void closeUdp() {
        ShareDatagram active = udp;
        udp = null;
        if (active != null) active.close();
    }

    private void disableUdp() {
        closeUdp();
        tryUdp = false;
        android.util.Log.i("iFruitShare", "UDP unavailable, using TLS video");
    }

    boolean takeSync() throws IOException {
        ShareDatagram active = udp;
        if (active != null) {
            int status;
            try { status = active.poll(SystemClock.elapsedRealtime()); }
            catch (IOException | RuntimeException failure) {
                disableUdp();
                throw new SwitchToTcp();
            }
            if (status == 205) return true;
            if (status == 422) decoderRejected = true;
            else if (status != 204) throw new IOException("Android tile unavailable");
        }
        return wire.takeSync();
    }

    boolean sendAvc(byte[] frame, long capturedMs) throws IOException {
        if (stopped.get()) throw new IOException("Sharing ended");
        if (decoderRejected) return false;
        ShareDatagram active = udp;
        if (active == null) return wire.video(frame, capturedMs);
        long now = SystemClock.elapsedRealtime();
        if (now - keepAlive >= 4000) {
            wire.post("frame", null);
            keepAlive = now;
        }
        try {
            active.send(frame, capturedMs, now);
            return true;
        } catch (IOException | GeneralSecurityException | RuntimeException failure) {
            disableUdp();
            throw new SwitchToTcp();
        }
    }

    boolean drain() throws IOException {
        return wire.drain();
    }

    void send(byte[] jpeg) throws IOException {
        if (stopped.get()) throw new IOException("Sharing ended");
        if (jpeg != null) closeUdp();
        wire.post("frame", jpeg);
    }

    void close() {
        if (!stopped.compareAndSet(false, true)) return;
        closeUdp();
        try { raw.close(); } catch (IOException ignored) {}
        // A write can be blocked while Stop is pressed. A separate socket
        // cancels the same session. The host lease also expires on link loss.
        try (Socket stop = new Socket(); Socket tls = endpoint.connect(stop)) {
            new ShareWire(headers, tls.getInputStream(), tls.getOutputStream()).post("stop", null);
        } catch (IOException ignored) {}
    }
}
