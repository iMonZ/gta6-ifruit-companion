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
    private boolean outstanding;

    ShareWire(String headers, InputStream input, OutputStream output) {
        this.headers = headers;
        this.input = input;
        this.output = output;
    }

    private void write(String action, byte[] data) throws IOException {
        int n = data == null ? 0 : data.length;
        if (n > LIMIT) throw new IOException("Frame too large");
        output.write(("POST /api/share/" + action + headers
                + ("avc".equals(action) ? "video/avc" : "image/jpeg")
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
        return read(true).code == 204;
    }

    boolean video(byte[] frame) throws IOException {
        // Let the next picture go out before waiting for its predecessor's
        // reply. A third request cannot pass until the oldest is confirmed.
        write("avc", frame);
        boolean accepted = drain();
        outstanding = true;
        if (accepted) return true;
        // A P picture after a rejected picture may also fail. Consume both
        // responses before the JPEG reset. Never retry a partial upload.
        drain();
        return false;
    }

    HttpWire.Response post(String action, byte[] jpeg) throws IOException {
        drain();
        write(action, jpeg);
        return read(false);
    }
}
