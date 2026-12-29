package com.gta6.ifruit;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.WritableByteChannel;
import java.util.concurrent.locks.LockSupport;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** One AVC burst. This class only handles sealed media and authenticated feedback. */
final class ShareDatagram implements AutoCloseable {
    static final int LIMIT = 1200, FRAGMENT = LIMIT - 40;
    private final DatagramChannel channel;
    private final Cipher seal, open;
    private final SecretKeySpec tx, rx;
    private final ByteBuffer packet = ByteBuffer.allocate(LIMIT);
    private final ByteBuffer body = ByteBuffer.allocate(FRAGMENT + 12);
    // Legacy acceptances, probes and refreshes remain 30 bytes. One extra
    // byte distinguishes an oversized, truncated datagram from a valid one.
    private static final int SHORT_REPLY = 30, TIMED_REPLY = 54;
    private final ByteBuffer reply = ByteBuffer.allocate(TIMED_REPLY + 1);
    private final ByteBuffer status = ByteBuffer.allocate(TIMED_REPLY - 28);
    private final ShareStats.Burst delivery = new ShareStats.Burst();
    private long sent, acknowledged, lastReply;
    private final ShareStats stats;
    // A new channel starts a fresh sequence space. A late ACK outside the
    // ring can still drive recovery but must never time a different picture.
    private final long[] starts = new long[64];
    private final Recovery recovery = new Recovery();
    private final WriteBudget writes = new WriteBudget();

    static final class QueueFull extends IOException {}

    /** Only a zero-byte write can be retried. One shared allowance per picture. */
    static class WriteBudget {
        private int retries;
        private long spent;

        void reset() { retries = 0; spent = 0; }

        long pause(long nanos) {
            long start = System.nanoTime();
            LockSupport.parkNanos(nanos);
            return System.nanoTime() - start;
        }

        void write(WritableByteChannel socket, ByteBuffer sealed, ShareStats stats) throws IOException {
            int length = sealed.remaining();
            int written = socket.write(sealed);
            if (written == length) return;
            // Retry the original sealed bytes only. Never split, rewind or
            // reseal a datagram, and never retry an ambiguous I/O error.
            while (written == 0 && sealed.remaining() == length) {
                long wait = 200_000L << retries;
                if (retries >= 3 || spent + wait > 2_000_000L
                        || Thread.currentThread().isInterrupted()) break;
                retries++;
                spent += pause(wait);
                if (spent > 2_000_000L || Thread.currentThread().isInterrupted()) break;
                written = socket.write(sealed);
                if (written == length) {
                    stats.queueRecovered();
                    return;
                }
            }
            if (written == 0) throw new QueueFull();
            throw new IOException("Incomplete datagram");
        }
    }

    // A single delayed batch can contain many 205s. Give the encoder time
    // to produce an IDR, but bound both feedback loss and failed recovery.
    static final class Recovery {
        private long since = -1, requested = -1;
        private int retry;
        private long beforeRefresh;
        private boolean expedited;

        int update(long now, long silence, int status, long sent, long acknowledged) throws IOException {
            if (status == 204) {
                since = requested = -1;
                retry = 0;
                expedited = false;
            } else if (status == 205 && since < 0) {
                since = now;
            }
            if (silence >= 850 || (since >= 0 && now - since >= 900))
                throw new IOException("UDP delivery stalled");
            // Probe with an independent picture even if the refresh reply
            // was lost. Never request a new keyframe for each stale ACK.
            // Two pictures without feedback justify an earlier probe.
            // A negative reply to a picture sent *after* our request is
            // evidence the refresh hasn't repaired the chain. Advance one
            // retry, but never for delayed replies to older pictures.
            boolean early = status == 205 && requested >= 0 && !expedited
                    && acknowledged > beforeRefresh && now - requested >= 30;
            boolean silent = silence >= (sent - acknowledged >= 2 ? 80 : 120);
            if (early || ((since >= 0 || silent) && (requested < 0 || now - requested >= retry))) {
                expedited |= requested >= 0;
                beforeRefresh = sent;
                retry = requested < 0 ? 90 : 180;
                requested = now;
                return 205;
            }
            return 204;
        }
    }

    static ShareDatagram connect(InetSocketAddress remote, String keys, ShareStats stats) throws IOException, GeneralSecurityException {
        if (keys == null || !keys.matches("[a-f0-9]{128}")) throw new IOException("No UDP offer");
        byte[] raw = new byte[64];
        for (int i = 0; i < raw.length; i++)
            raw[i] = (byte) Integer.parseInt(keys.substring(2*i, 2*i+2), 16);
        ShareDatagram stream = new ShareDatagram(raw, stats);
        try {
            stream.channel.connect(remote);
            stream.channel.socket().setSoTimeout(250);
            stream.sendPart(0, 0, 0, null);
            DatagramPacket response = new DatagramPacket(stream.reply.array(), stream.reply.capacity());
            stream.channel.socket().receive(response);
            if (response.getLength() != SHORT_REPLY || stream.feedback(0, SHORT_REPLY) != 204)
                throw new IOException("UDP probe failed");
            stream.channel.configureBlocking(false);
            return stream;
        } catch (IOException | RuntimeException | GeneralSecurityException e) {
            stream.close();
            throw e;
        }
    }

    private ShareDatagram(byte[] raw, ShareStats stats) throws GeneralSecurityException, IOException {
        this.stats = stats;
        tx = new SecretKeySpec(raw, 0, 32, "AES");
        rx = new SecretKeySpec(raw, 32, 32, "AES");
        Arrays.fill(raw, (byte) 0);
        seal = Cipher.getInstance("AES/GCM/NoPadding");
        open = Cipher.getInstance("AES/GCM/NoPadding");
        channel = DatagramChannel.open();
    }

    private void sendPart(long number, int part, long stamp, byte[] frame)
            throws IOException, GeneralSecurityException {
        packet.clear();
        packet.putLong(number).putInt(part);
        body.clear();
        if (frame != null) {
            int offset = part * FRAGMENT;
            body.putLong(stamp).putInt(frame.length)
                    .put(frame, offset, Math.min(FRAGMENT, frame.length - offset));
        }
        seal.init(Cipher.ENCRYPT_MODE, tx, new GCMParameterSpec(128, packet.array(), 0, 12));
        int length = 12 + seal.doFinal(body.array(), 0, body.position(), packet.array(), 12);
        packet.position(0);
        packet.limit(length);
        writes.write(channel, packet, stats);
    }

    private int feedback(long number, int length) throws GeneralSecurityException {
        if (reply.getLong(0) != number || reply.getInt(8) != 0) return -1;
        open.init(Cipher.DECRYPT_MODE, rx, new GCMParameterSpec(128, reply.array(), 0, 12));
        open.doFinal(reply.array(), 12, length - 12, status.array(), 0);
        int code = status.getShort(0) & 0xffff;
        if (length == TIMED_REPLY) {
            if (code != 204) return -1;
            delivery.update(stats, number, status.getInt(2), status.getInt(6), status.getInt(10),
                    status.getInt(14), status.getInt(18), status.getInt(22));
        }
        return code;
    }

    static final int CONGESTED = -2;

    boolean behind() { return sent - acknowledged >= 3; }

    int poll(long now, ShareTransport transport) throws IOException {
        int code = 0;
        for (int i = 0; i < 32; i++) {
            reply.clear();
            int length = channel.read(reply);
            if (length == 0) break;
            if (length != SHORT_REPLY && length != TIMED_REPLY) continue;
            long n = reply.getLong(0);
            if (n <= acknowledged || n > sent) continue;
            int result;
            try { result = feedback(n, length); }
            catch (GeneralSecurityException invalid) { continue; }
            if (result < 0) continue;
            long skipped = n - acknowledged - 1;
            acknowledged = n;
            lastReply = now;
            if (result != 204 && result != 205) return result;
            if (result == 205 || sent - n < starts.length)
                stats.reply(ShareStats.Path.UDP, System.nanoTime() - starts[(int)(n % starts.length)], result == 205);
            if (transport.congested(skipped, result)) return CONGESTED;
            code = result;
        }
        return recovery.update(now, sent > acknowledged ? now - lastReply : 0, code, sent, acknowledged);
    }

    // Spread large pictures over small bursts. Time already spent
    // sealing/writing counts toward the budget. A delayed scheduler
    // never accumulates extra debt to repay on the next picture.
    static long pauseNanos(int part, long elapsed) {
        if (part <= 0 || part > 32 || part % 4 != 0) return 0;
        return Math.max(0, part / 4 * 600_000L - elapsed);
    }

    void send(byte[] frame, long captured, long now) throws IOException, GeneralSecurityException {
        if (sent == Long.MAX_VALUE || frame.length == 0 || frame.length > ShareWire.LIMIT)
            throw new IOException("Invalid video picture");
        if (sent == acknowledged) lastReply = now;
        writes.reset();
        ++sent;
        long start = System.nanoTime();
        for (int i = 0; i * FRAGMENT < frame.length; i++) {
            if (frame.length > FRAGMENT * 8 && i > 0 && i % 4 == 0) {
                long delay = pauseNanos(i, System.nanoTime() - start);
                if (delay > 0) java.util.concurrent.locks.LockSupport.parkNanos(delay);
            }
            sendPart(sent, i, captured, frame);
        }
        starts[(int)(sent % starts.length)] = start;
        stats.sent(ShareStats.Path.UDP, frame.length, start);
    }

    @Override public void close() {
        try { channel.close(); } catch (IOException ignored) {}
    }
}
