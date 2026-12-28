package com.gta6.ifruit;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** One worker, one ordered HTTP/1.1 connection. Only AVC may overlap responses. */
final class ShareWire {
    static final int LIMIT = 512 * 1024;
    private final String headers;
    private final InputStream input;
    private final OutputStream output;
    private boolean outstanding, sync;

    ShareWire(String headers, InputStream input, OutputStream output) {
        this.headers = headers;
        this.input = input;
        this.output = output;
    }

    private void write(String action, byte[] data, long stamp, boolean offer) throws IOException {
        int n = data == null ? 0 : data.length;
        if (n > LIMIT) throw new IOException("Frame too large");
        output.write(("POST /api/share/" + action + headers
                + ("avc".equals(action) ? "video/avc" : "image/jpeg")
                + (offer ? "\r\nX-iFruit-Datagram: 1" : "")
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
        if (!outstanding) return true;
        outstanding = false;
        HttpWire.Response response = read(true);
        sync = response.requestSync;
        return response.code == 204;
    }

    boolean takeSync() {
        boolean requested = sync;
        sync = false;
        return requested;
    }

    String offer() throws IOException {
        if (outstanding) throw new IOException("Pending TCP video");
        write("frame", null, 0, true);
        return read(false).datagram;
    }

    boolean video(byte[] frame, long stamp) throws IOException {
        // Let the next picture go out before waiting for its predecessor's
        // reply. A third request cannot pass until the oldest is confirmed.
        write("avc", frame, stamp, false);
        boolean accepted = drain();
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
        write(action, jpeg, stamp, false);
        return read(false);
    }
}
