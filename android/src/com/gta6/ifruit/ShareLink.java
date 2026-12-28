package com.gta6.ifruit;

import android.content.Context;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

/** One acknowledged image at a time. No replay, redirects, or cleartext fallback. */
final class ShareLink {
    private final String session = UUID.randomUUID().toString().replace("-", "");
    private final String headers;
    final boolean avc;
    private final HttpWire.Endpoint endpoint;
    private final Socket raw = new Socket();
    private final AtomicBoolean stopped = new AtomicBoolean();
    private final InputStream input;
    private final OutputStream output;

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
            input = new BufferedInputStream(connected.getInputStream());
            output = new BufferedOutputStream(connected.getOutputStream());
            avc = post("start", null, input, output).avc
                    && c.getSharedPreferences("ifruit", Context.MODE_PRIVATE).getBoolean("share_avc", true);
        } catch (IOException | RuntimeException e) {
            raw.close();
            throw e;
        }
    }

    private HttpWire.Response post(String action, byte[] data, InputStream in, OutputStream out) throws IOException {
        int n = data == null ? 0 : data.length;
        if (n > 512 * 1024) throw new IOException("Frame too large");
        out.write(("POST /api/share/" + action + headers + ("avc".equals(action) ? "video/avc" : "image/jpeg")
                + "\r\nContent-Length: " + n + "\r\n\r\n")
                .getBytes(StandardCharsets.US_ASCII));
        if (n > 0) out.write(data);
        out.flush();
        HttpWire.Response response = HttpWire.readResponse(in);
        if (response.code == 204) return response;
        if ("avc".equals(action) && response.code == 422 && !response.closeAfter) {
            response.readBody(in);
            return response;
        }
        throw new IOException("Android tile unavailable");
    }

    boolean sendAvc(byte[] frame) throws IOException {
        return post("avc", frame, input, output).code == 204;
    }

    void send(byte[] jpeg) throws IOException {
        if (stopped.get()) throw new IOException("Sharing ended");
        post("frame", jpeg, input, output);
    }

    void close() {
        if (!stopped.compareAndSet(false, true)) return;
        try { raw.close(); } catch (IOException ignored) {}
        // A write can be blocked while Stop is pressed. A separate socket
        // cancels the same session. The host lease also expires on link loss.
        try (Socket stop = new Socket(); Socket tls = endpoint.connect(stop)) {
            post("stop", null, new BufferedInputStream(tls.getInputStream()), tls.getOutputStream());
        } catch (IOException ignored) {}
    }
}
