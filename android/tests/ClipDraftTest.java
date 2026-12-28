package com.gta6.ifruit;

import java.io.*;
import java.nio.ByteBuffer;
import java.util.Arrays;

public class ClipDraftTest {
    private static void check(boolean b) { if (!b) throw new AssertionError(); }

    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream file = new ByteArrayOutputStream();
        ClipDraft.Writer writer = new ClipDraft.Writer(file);
        writer.format(ByteBuffer.wrap(new byte[]{5, 6}), null);
        int header = file.size();
        for (int i = 0; i < 4; i++) {
            ByteBuffer data = ByteBuffer.wrap(new byte[]{3, (byte)i, 7, 8});
            writer.sample(data, 1, 2, i * 140_000L, i == 0);
        }
        byte[] valid = file.toByteArray();
        int size = (valid.length - header) / 4;
        for (int n = header; n <= valid.length; n++) {
            ClipDraft.Reader reader = new ClipDraft.Reader(new ByteArrayInputStream(valid, 0, n));
            check(Arrays.equals(reader.sps, new byte[]{5, 6}) && reader.pps.length == 0);
            int count = 0;
            while (reader.next()) {
                check(reader.time == count * 140_000L && reader.key == (count == 0));
                check(reader.length == 2 && reader.data[0] == count && reader.data[1] == 7);
                count++;
            }
            check(count == (n - header) / size);
            check(reader.playable() == (count >= 3));
        }
        for (int n = 0; n < header; n++) {
            try {
                new ClipDraft.Reader(new ByteArrayInputStream(valid, 0, n));
                throw new AssertionError("accepted truncated format");
            } catch (IOException expected) {}
        }
        for (int i = 0; i < header; ++i) {
            valid[i] ^= 1;
            try {
                new ClipDraft.Reader(new ByteArrayInputStream(valid));
                throw new AssertionError("accepted damaged format");
            } catch (IOException expected) {}
            valid[i] ^= 1;
        }
        for (int i = header; i < valid.length; ++i) {
            valid[i] ^= 1;
            ClipDraft.Reader reader = new ClipDraft.Reader(new ByteArrayInputStream(valid));
            while (reader.next()) {}
            check(reader.count == (i - header) / size);
            check(reader.playable() == (reader.count >= 3));
            valid[i] ^= 1;
        }
        try {
            writer.sample(ByteBuffer.allocate(1), 0, 1, 0, true);
            throw new AssertionError("accepted non-increasing timestamp");
        } catch (IOException expected) {}
        // Hardware encoders can return separate parameter sets and a direct output buffer.
        file.reset();
        writer = new ClipDraft.Writer(file);
        writer.format(ByteBuffer.wrap(new byte[]{1}), ByteBuffer.wrap(new byte[]{2}));
        ByteBuffer direct = ByteBuffer.allocateDirect(5);
        direct.put(new byte[]{9, 8, 7, 6, 5}).flip().position(1);
        try {
            writer.sample(direct, 1, 2, 0, false);
            throw new AssertionError("accepted first sample without sync");
        } catch (IOException expected) {}
        writer.sample(direct, 1, 2, 0, true);
        writer.sample(direct, 2, 2, 250_000, false);
        check(direct.position() == 1);
        ClipDraft.Reader replay = new ClipDraft.Reader(new ByteArrayInputStream(file.toByteArray()));
        check(replay.sps[0] == 1 && replay.pps[0] == 2);
        check(replay.next() && replay.key && replay.data[0] == 8 && replay.data[1] == 7);
        check(replay.next() && !replay.key && replay.data[0] == 7 && replay.data[1] == 6);
        check(replay.playable() && !replay.next());
        System.out.println("Camera draft tests passed");
    }
}
