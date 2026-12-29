package com.gta6.ifruit;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.FileInputStream;
import java.util.Arrays;

/** Verify the actual Java reader against original length-prefixed camera JPEGs. */
public final class PackArchive {
    public static void main(String[] args) throws Exception {
        MjpegStream.Jpeg jpeg = new MjpegStream.Jpeg();
        try (DataInputStream source = new DataInputStream(new BufferedInputStream(new FileInputStream(args[0])));
             BufferedInputStream wire = new BufferedInputStream(new FileInputStream(args[1]))) {
            int count = 0;
            while (source.available() != 0) {
                int size = Integer.reverseBytes(source.readInt());
                if (size < 46 || size > 96 * 1024) throw new AssertionError("Invalid source size");
                byte[] original = new byte[size];
                source.readFully(original);
                jpeg.read(wire, true);
                if (jpeg.length != size || jpeg.publishedUs() < 0
                        || !Arrays.equals(original, 0, size, jpeg.bytes, 0, size)
                        || wire.read() != 13 || wire.read() != 10)
                    throw new AssertionError("Reconstruction failed at " + count);
                count++;
            }
            if (count == 0 || wire.read() != -1) throw new AssertionError("Unexpected picture count");
            System.out.println(count + " pictures matched byte for byte");
        }
    }
}
