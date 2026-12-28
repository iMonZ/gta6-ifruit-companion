package com.gta6.ifruit;

import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Handler;
import android.os.Looper;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import android.os.SystemClock;

/** Device-only regression. Uses the real encoder on a worker without a UI EGL context. */
public final class SurfaceTrial {
    private static void projection(Bitmap image) throws Exception {
        ShareFrames fit = new ShareFrames(1080, 2400);
        Semaphore available = new Semaphore(0);
        try (ProjectionSurface gpu = new ProjectionSurface(fit,
                new Handler(Looper.getMainLooper()), available::release)) {
            Paint paint = new Paint();
            for (int i = 0; i < 4; i++) {
                Canvas canvas = gpu.surface().lockCanvas(null);
                canvas.drawColor(Color.BLUE);
                paint.setColor(i < 2 ? Color.RED : Color.GREEN);
                canvas.drawRect(0, 0, canvas.getWidth(), canvas.getHeight() / 2, paint);
                gpu.surface().unlockCanvasAndPost(canvas);
                if (!available.tryAcquire(2, TimeUnit.SECONDS) || gpu.changed() != (i % 2 == 0))
                    throw new IllegalStateException("GPU change detection " + i);
                gpu.snapshot(image);
                if (image.getPixel(256, 100) != paint.getColor()
                        || image.getPixel(256, 924) != Color.BLUE
                        || image.getPixel(10, 512) != Color.BLACK)
                    throw new IllegalStateException("GPU fit, color or orientation");
                try (ShareAvc encoder = new ShareAvc(gpu)) {
                    if (encoder.encode(image).length < 5) throw new IllegalStateException("GPU submission");
                }
            }
        }
    }

    public static void run() throws Exception {
        Bitmap image = Bitmap.createBitmap(ShareFrames.WIDTH, ShareFrames.HEIGHT, Bitmap.Config.ARGB_8888);
        try {
            projection(image);
            // A codec must drain even its first picture before receiving a second.
            // Repeat on the same thread to exercise release after a still period.
            for (int run = 0; run < 3; run++) {
                try (ShareAvc encoder = new ShareAvc()) {
                    for (int i = 0; i < 30; i++) {
                        long start = SystemClock.elapsedRealtime();
                        if (i > 0) encoder.adjust(i == 8 || i == 18, false);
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
