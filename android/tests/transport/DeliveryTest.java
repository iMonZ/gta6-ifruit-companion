package com.gta6.ifruit;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

/** Production Android wire classes against the packaged Linux relay on loopback. */
public final class DeliveryTest {
    private static long now() { return TimeUnit.NANOSECONDS.toMillis(System.nanoTime()); }

    private static void exercise(Socket socket, String headers, boolean slowGame) throws Exception {
        ShareStats stats = new ShareStats();
        ShareWire wire = new ShareWire(headers, socket.getInputStream(), socket.getOutputStream(), stats);
        if (!wire.post("start", null, now()).avc) throw new AssertionError("AVC offer");
        InetSocketAddress peer = new InetSocketAddress(socket.getInetAddress(), socket.getPort());
        ShareTransport policy = new ShareTransport(ShareTransport.AUTO);
        try (ShareDatagram udp = ShareDatagram.connect(peer, wire.offer(), stats)) {
            for (int n = 1; n <= 2; n++) {
                // A synthetic independent unit identifies the fixture delay.
                byte[] idr = {0, 0, 1, 0x65, (byte)(slowGame && n == 2 ? 1 : 0)};
                long start = now();
                udp.send(idr, start, start);
                if (!slowGame && n == 2) Thread.sleep(410);
                while (stats.snapshot(0).feedback[ShareStats.Path.UDP.ordinal()].length < n) {
                    if (now() - start > 1500) throw new AssertionError("missing acceptance");
                    udp.poll(now(), policy);
                    Thread.sleep(2);
                }
            }
        } finally {
            wire.post("stop", null);
        }
        String report = stats.snapshot(System.nanoTime()).report();
        String expected = "Game response gaps · UDP\n" + (slowGame ? 1 : 0) + " of 1 over 250 ms";
        if (!report.contains(expected) || !report.contains("Session · 1 of 2 over 250 ms"))
            throw new AssertionError(report);
        System.out.println((slowGame ? "Delayed game" : "Delayed poll") + " passed");
    }

    public static void main(String[] args) throws Exception {
        BufferedReader input = new BufferedReader(new InputStreamReader(System.in));
        String url = "https://127.0.0.1:" + Integer.parseInt(args[0]);
        HttpWire.paired(url, input.readLine());
        String auth = input.readLine();
        HttpWire.Endpoint endpoint = new HttpWire.Endpoint(url);
        if (!endpoint.pinned()) throw new AssertionError("missing pin");
        for (boolean slow : new boolean[]{false, true}) {
            try (Socket raw = new Socket(); Socket tls = endpoint.connect(raw)) {
                String headers = " HTTP/1.1\r\nHost: " + endpoint.authority
                        + "\r\nAuthorization: Bearer " + auth
                        + "\r\nX-iFruit-Share: " + UUID.randomUUID().toString().replace("-", "")
                        + "\r\nContent-Type: ";
                exercise(tls, headers, slow);
            }
        }
    }
}
