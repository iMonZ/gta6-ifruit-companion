package com.gta6.ifruit;

import android.graphics.Bitmap;
import android.graphics.Color;
import android.os.SystemClock;

/** Device-only regression. Uses the real encoder on a worker without a UI EGL context. */
public final class SurfaceTrial {
    public static void run() throws Exception {
        Bitmap image = Bitmap.createBitmap(ShareFrames.WIDTH, ShareFrames.HEIGHT, Bitmap.Config.ARGB_8888);
        try {
            // A codec must drain even its first picture before receiving a second.
            // Repeat on the same thread to exercise release after a still period.
            for (int run = 0; run < 3; run++) {
                try (ShareAvc encoder = new ShareAvc()) {
                    for (int i = 0; i < 30; i++) {
                        long start = SystemClock.elapsedRealtime();
                        image.eraseColor(Color.rgb(i * 8, 90, 240 - i * 8));
                        byte[] accessUnit = encoder.encode(image);
                        if (accessUnit == null || accessUnit.length < 5 || accessUnit.length > 512 * 1024)
                            throw new IllegalStateException("Missing or invalid output at frame " + i);
                        Thread.sleep(Math.max(1, 33 - (SystemClock.elapsedRealtime() - start)));
                    }
                }
            }
        } finally {
            image.recycle();
        }
    }
}
