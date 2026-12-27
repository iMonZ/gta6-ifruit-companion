package com.gta6.ifruit.testgrid;

import android.graphics.*;
import android.media.*;
import android.os.BatteryManager;
import android.os.SystemClock;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.*;
import java.util.LongSummaryStatistics;

/** Offline encoder trial. The only input is our own grid. No camera, display capture or files. */
final class CodecTrial {
    private static final int W = 512, H = 1024, N = 300, FPS = 30;
    private final Bitmap source = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888);
    private final Canvas canvas = new Canvas(source);
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final int[] pixels = new int[W * H];
    private final long[] submitted = new long[N], age = new long[N], encode = new long[N];
    private final byte[] row = new byte[W];

    private static long us() { return SystemClock.elapsedRealtimeNanos() / 1000; }

    private static String charge(BatteryManager battery) {
        int value = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER);
        return value == Integer.MIN_VALUE ? "unsupported" : value + " uAh";
    }

    // Signed whole-device readings. A charger or coarse fuel gauge can hide codec demand.
    String run(boolean jpeg, BatteryManager battery) throws Exception {
        LongSummaryStatistics current = new LongSummaryStatistics();
        String before = charge(battery);
        boolean charging = battery.isCharging();
        ScheduledExecutorService sampler = Executors.newSingleThreadScheduledExecutor();
        sampler.scheduleAtFixedRate(() -> {
            int value = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW);
            if (value != Integer.MIN_VALUE) current.accept(value);
        }, 0, 250, TimeUnit.MILLISECONDS);
        String result;
        try {
            result = jpeg ? jpeg() : measure();
        } finally {
            sampler.shutdownNow();
        }
        boolean ended = sampler.awaitTermination(1, TimeUnit.SECONDS);
        String reading = !ended || current.getCount() == 0 ? "unsupported (n=0)"
                : String.format(Locale.US, "%.0f uA (n=%d, range %d..%d)", current.getAverage(),
                        current.getCount(), current.getMin(), current.getMax());
        android.util.Log.i("iFruitGrid", (jpeg ? "JPEG" : "AVC") + " CURRENT_NOW mean " + reading
                + ", charge " + before + " -> " + charge(battery)
                + ", charging " + charging + " -> " + battery.isCharging());
        return result;
    }

    String jpeg() throws Exception {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(128 * 1024);
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inMutable = true;
        long bytes = 0, start = us();
        for (int i = 0; i < N; i++) {
            long wait = start + i * 1_000_000L / FPS - us();
            if (wait > 0) Thread.sleep(wait / 1000, (int)(wait % 1000 * 1000));
            long stamp = us();
            GridActivity.drawGrid(canvas, paint, stamp / 1000, "AVC");
            out.reset();
            long queued = us();
            if (!source.compress(Bitmap.CompressFormat.JPEG, 75, out)) throw new IllegalStateException();
            byte[] jpg = out.toByteArray();
            encode[i] = us() - queued;
            bytes += jpg.length;
            options.inBitmap = BitmapFactory.decodeByteArray(jpg, 0, jpg.length, options);
            if (options.inBitmap == null) throw new IllegalStateException("Decode failed");
            age[i] = us() - stamp;
        }
        long elapsed = Math.max(us() - start, N * 1_000_000L / FPS);
        Arrays.sort(age);
        Arrays.sort(encode);
        int mid = (N - 1) / 2, p95 = (N * 95 - 1) / 100;
        return String.format(Locale.US, "JPEG 75, %d frames, %.1f fps%n%.0f kbps, %.1f KiB/frame%n"
                + "Draw to decoded p50/p95 %.1f / %.1f ms%nEncode p50/p95 %.1f / %.1f ms",
                N, N * 1_000_000.0 / elapsed, bytes * 8000.0 / elapsed, bytes / 1024.0 / N,
                age[mid] / 1000.0, age[p95] / 1000.0, encode[mid] / 1000.0, encode[p95] / 1000.0);
    }

    private void fill(Image image, long stamp) {
        GridActivity.drawGrid(canvas, paint, stamp / 1000, "AVC");
        source.getPixels(pixels, 0, W, 0, 0, W, H);
        Image.Plane[] planes = image.getPlanes();
        ByteBuffer y = planes[0].getBuffer(), u = planes[1].getBuffer(), v = planes[2].getBuffer();
        if (planes[0].getPixelStride() != 1) throw new IllegalStateException("Luma layout");
        int yStride = planes[0].getRowStride(), uStride = planes[1].getRowStride();
        int vStride = planes[2].getRowStride();
        int uStep = planes[1].getPixelStride(), vStep = planes[2].getPixelStride();
        for (int j = 0; j < H; ++j) {
            for (int i = 0; i < W; ++i) {
                int rgb = pixels[j * W + i];
                int red = rgb >> 16 & 255, green = rgb >> 8 & 255, blue = rgb & 255;
                row[i] = (byte)(16 + ((66 * red + 129 * green + 25 * blue + 128) >> 8));
                if (((j | i) & 1) != 0) continue;
                u.put(j / 2 * uStride + i / 2 * uStep,
                        (byte)(128 + ((-38 * red - 74 * green + 112 * blue + 128) >> 8)));
                v.put(j / 2 * vStride + i / 2 * vStep,
                        (byte)(128 + ((112 * red - 94 * green - 18 * blue + 128) >> 8)));
            }
            y.position(j * yStride).put(row);
        }
    }

    String measure() throws Exception {
        MediaFormat config = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, W, H);
        config.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
        config.setInteger(MediaFormat.KEY_BIT_RATE, 1_800_000);
        config.setInteger(MediaFormat.KEY_FRAME_RATE, FPS);
        config.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        config.setInteger(MediaFormat.KEY_MAX_B_FRAMES, 0);
        MediaCodec codec = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC);
        try {
            codec.configure(config, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            codec.start();
            int count = 0, produced = 0;
            long start = us(), next = start, bytes = 0;
            long[] stamps = new long[N];
            boolean ended = false;
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            while (us() - start < 20_000_000) {
                if (Thread.interrupted()) throw new InterruptedException();
                if (!ended && us() >= next) {
                    int input = codec.dequeueInputBuffer(1000);
                    if (input >= 0 && count == N) {
                        codec.queueInputBuffer(input, 0, 0, us(), MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                        ended = true;
                    } else if (input >= 0) {
                        long stamp = us();
                        Image image = codec.getInputImage(input);
                        if (image == null) throw new IllegalStateException("No YUV image");
                        fill(image, stamp);
                        stamps[count] = stamp;
                        submitted[count] = us();
                        codec.queueInputBuffer(input, 0, W * H * 3 / 2, stamp, 0);
                        ++count;
                        next = start + count * 1_000_000L / FPS;
                    }
                }
                int output = codec.dequeueOutputBuffer(info, 1500);
                if (output < 0) continue;
                long now = us();
                bytes += info.size;
                if (info.size > 0 && (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                    int index = Arrays.binarySearch(stamps, 0, count, info.presentationTimeUs);
                    if (index < 0 || produced == N) throw new IllegalStateException("Unexpected frame");
                    age[produced] = now - info.presentationTimeUs;
                    encode[produced++] = now - submitted[index];
                }
                codec.releaseOutputBuffer(output, false);
                if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) break;
            }
            double seconds = (us() - start) / 1_000_000.0;
            if (produced == 0) throw new IllegalStateException("No encoded frames");
            Arrays.sort(age, 0, produced);
            Arrays.sort(encode, 0, produced);
            int mid = (produced - 1) / 2, p95 = (produced * 95 - 1) / 100;
            return String.format(Locale.US, "%s%n%d/%d frames   %.1f fps   %.0f kbps%n"
                            + "Draw to AVC p50/p95   %.1f / %.1f ms%nQueue to AVC p50/p95  %.1f / %.1f ms",
                    codec.getName(), produced, N, produced / seconds, bytes * 8 / seconds / 1000,
                    age[mid] / 1000.0, age[p95] / 1000.0, encode[mid] / 1000.0, encode[p95] / 1000.0);
        } finally {
            codec.release();
            source.recycle();
        }
    }
}
