package com.gta6.ifruit.testgrid;

import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.View;
import android.view.MotionEvent;
import android.view.WindowManager;
import android.webkit.*;

/** A moving target to select in Android's single-app screen sharing chooser. Tap to freeze. */
public final class GridActivity extends Activity {
    private Thread test;
    private Grid grid;
    private PlaybackGauge gauge;
    private WebView web;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        grid = new Grid();
        if (grid.footage && grid.measurePower) gauge = new PlaybackGauge(this);
        setContentView(grid);
        runTest(getIntent());
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        runTest(intent);
    }

    private void runTest(Intent intent) {
        if (test != null && test.isAlive()) return;
        if (web != null) {
            setContentView(grid);
            web.destroy();
            web = null;
        }
        if (intent.hasExtra("touchRun")) {
            grid.startTouches(intent.getIntExtra("touchRun", 0));
            return;
        }
        if (intent.getBooleanExtra("web", false)) {
            runWebTrial();
            return;
        }
        if (intent.getBooleanExtra("surface", false)) {
            test = new Thread(() -> {
                try {
                    com.gta6.ifruit.SurfaceTrial.run();
                    Log.i("iFruitGrid", "Surface trial passed");
                } catch (InterruptedException cancelled) {
                    Thread.currentThread().interrupt();
                } catch (Exception failure) {
                    Log.e("iFruitGrid", "Surface trial failed", failure);
                }
            }, "grid-surface");
            test.start();
            return;
        }
        boolean jpeg = intent.getBooleanExtra("jpeg", false);
        if (!jpeg && !intent.getBooleanExtra("codec", false)) {
            grid.note = "";
            grid.invalidate();
            return;
        }
        grid.note = jpeg ? "Measuring JPEG…" : "Measuring AVC…";
        grid.invalidate();
        test = new Thread(() -> {
            String result;
            try { result = new CodecTrial().run(jpeg, getSystemService(android.os.BatteryManager.class)); }
            catch (InterruptedException cancelled) { return; }
            catch (Exception failure) { Log.e("iFruitGrid", "AVC trial", failure); result = "AVC trial failed"; }
            Log.i("iFruitGrid", result);
            String text = result;
            runOnUiThread(() -> { grid.note = text; grid.invalidate(); });
        }, "grid-h264");
        test.start();
    }

    private void runWebTrial() {
        web = new WebView(this);
        web.getSettings().setBlockNetworkLoads(true);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setGeolocationEnabled(false);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        // Both peers live in a single in-memory document. There is no web
        // server, external page, signalling service or permission bridge.
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return true;
            }

            @Override public void onPageFinished(WebView view, String ignored) {
                view.evaluateJavascript("document.getElementById('source') !== null", ok ->
                        Log.i("iFruitGrid", "GRID: bundled canvas=" + ok));
            }
        });
        boolean sockets = checkSelfPermission(android.Manifest.permission.INTERNET)
                == android.content.pm.PackageManager.PERMISSION_GRANTED;
        Log.i("iFruitGrid", "GRID: ICE socket permission=" + sockets + ", network loads disabled");
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(ConsoleMessage message) {
                if (message.message().startsWith("GRID:")) Log.i("iFruitGrid", message.message());
                else if (message.messageLevel() == ConsoleMessage.MessageLevel.ERROR)
                    Log.i("iFruitGrid", "GRID: script error at line " + message.lineNumber());
                return true;
            }
        });
        setContentView(web);
        try (java.io.InputStream in = getAssets().open("trial.html")) {
            byte[] html = new byte[16384];
            int count = 0, n;
            while (count < html.length && (n = in.read(html, count, html.length - count)) > 0) count += n;
            web.loadDataWithBaseURL("https://localhost/", new String(html, 0, count,
                    java.nio.charset.StandardCharsets.UTF_8), "text/html", null, null);
        } catch (java.io.IOException error) {
            Log.e("iFruitGrid", "Local WebView trial unavailable", error);
        }
    }

    @Override protected void onResume() {
        super.onResume();
        if (gauge != null) gauge.resume();
    }

    @Override protected void onPause() {
        if (gauge != null) gauge.pause();
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (test != null) test.interrupt();
        if (web != null) web.destroy();
        super.onDestroy();
    }

    private final class Grid extends View {
        final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        boolean frozen, footage, measurePower;
        private int run, presses, drawn;
        private int marker;

        // Mask Walsh rows and reserve four dark cells for strip alignment.
        // Symbols differ in at least 12 cells. Zero taps has its own symbol.
        private int marker(int n) {
            int bits = 0x6a39b45c;
            for (int i = 0; i < 32; i++) {
                if ((Integer.bitCount(n & i) & 1) != 0) bits ^= 1 << i;
            }
            return bits & 0x0fffffff;
        }

        void startTouches(int id) {
            run = id;
            presses = drawn = 0;
            marker = marker(0);
            frozen = false;
            invalidate();
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            if (run <= 0) return super.onTouchEvent(e);
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                if (presses >= 31) {
                    Log.w("TapProbe", "overflow " + run);
                    return true;
                }
                // MotionEvent times use uptime. Convert at dispatch to the
                // elapsed clock sampled by the desktop via /proc/uptime.
                long uptime = SystemClock.uptimeMillis();
                long dispatched = SystemClock.elapsedRealtime();
                long event = dispatched - (uptime - e.getEventTime());
                marker = marker(++presses);
                Log.i("TapProbe", "down " + run + " " + presses + " " + event + " " + dispatched);
                invalidate();
            }
            return true;
        }
        private final Rect target = new Rect(16, 292, 496, 980);
        private long lastFrame = -1;
        private Bitmap current;
        long shown;
        String note = "";

        Grid() {
            super(GridActivity.this);
            try {
                String[] images = getAssets().list("footage");
                footage = images != null && images.length == 252;
                measurePower = java.util.Arrays.asList(getAssets().list("")).contains("power-trial");
            } catch (java.io.IOException ignored) { /* Plain grid build. */ }
            setOnClickListener(view -> { frozen = !frozen; invalidate(); });
        }

        @Override protected void onDraw(Canvas c) {
            if (!frozen && footage) {
                long frame = SystemClock.elapsedRealtime() / 40;
                if (lastFrame != frame) {
                    try (java.io.InputStream in = getAssets().open("footage/" + (frame % 252) + ".jpg")) {
                        current = BitmapFactory.decodeStream(in);
                    } catch (java.io.IOException e) {
                        throw new IllegalStateException(e);
                    }
                    if (gauge != null && current != null) gauge.frame();
                    lastFrame = frame;
                    shown = SystemClock.elapsedRealtime();
                }
            } else if (!frozen) {
                shown = SystemClock.elapsedRealtime();
            }
            c.drawColor(0xff090f21);
            float scale = Math.min(getWidth() / 512f, getHeight() / 1024f);
            c.translate((getWidth() - 512 * scale) / 2, (getHeight() - 1024 * scale) / 2);
            c.scale(scale, scale);
            String label = run > 0 ? "Touch " + presses : frozen ? "Paused"
                    : footage ? "Camera  /  25 fps" : "Tap to pause";
            drawGrid(c, paint, shown, label, !footage, run > 0 ? marker : shown);
            if (run > 0 && presses != drawn) {
                drawn = presses;
                Log.i("TapProbe", "draw " + run + " " + presses + " "
                        + marker + " " + SystemClock.elapsedRealtime() + " " + lastFrame);
            }
            if (current != null) c.drawBitmap(current, null, target, paint);
            paint.setTextSize(16);
            int y = 918;
            for (String line : note.split("\n")) {
                c.drawText(line, 20, y, paint);
                y += 23;
            }
            // Schedule only the next distinct camera picture. Drawing
            // identical buffers every vsync can back up SurfaceFlinger.
            if (!frozen && footage) {
                long next = (lastFrame + 1) * 40;
                postInvalidateDelayed(Math.max(1, next - SystemClock.elapsedRealtime()));
            } else if (!frozen) {
                postInvalidateOnAnimation();
            }
        }
    }

    private static void drawStamp(Canvas c, Paint p, long ms) {
        for (int bit = 0; bit < 32; bit++) {
            p.setColor(((ms >> (31 - bit)) & 1) == 1 ? Color.WHITE : Color.BLACK);
            c.drawRect(16 + bit * 15, 216, 31 + bit * 15, 269, p);
        }
    }

    static void drawGrid(Canvas c, Paint p, long ms, String label) {
        drawGrid(c, p, ms, label, true, ms);
    }

    private static void drawGrid(Canvas c, Paint p, long ms, String label, boolean showGrid, long stamp) {
        long frame = ms * 60 / 1000;
        p.setTypeface(Typeface.MONOSPACE);
        p.setColor(0xff122342);
        c.drawRect(0, 0, 512, 1024, p);
        p.setColor(0xff70ffe2);
        c.drawRect(0, 0, 512, 6, p);
        c.drawRect(0, 0, 6, 1024, p);
        p.setColor(0xffff6c90);
        c.drawRect(506, 0, 512, 1024, p);
        c.drawRect(0, 1018, 512, 1024, p);
        p.setColor(Color.WHITE);
        p.setTextSize(28);
        c.drawText("iFruit  /  " + label, 20, 62, p);
        p.setTextSize(37);
        c.drawText("Frame " + frame, 20, 130, p);
        c.drawText(ms + " ms", 20, 182, p);
        drawStamp(c, p, stamp);
        if (!showGrid) return;
        for (int row = 0; row < 9; ++row) {
            for (int col = 0; col < 8; ++col) {
                p.setColor(((col + row) & 1) == 0 ? 0xff337aa1 : 0xff204d7f);
                c.drawRect(16 + col * 60, 300 + row * 60, 74 + col * 60, 358 + row * 60, p);
            }
        }
        p.setColor(0xff88f4c6);
        float x = 16 + (ms % 1600) * 0.30f;
        c.drawRect(x - 6, 300, x + 6, 840, p);
        p.setColor(0xfffd5682);
        c.drawCircle(256 + (float)Math.sin(ms * .006) * 185,
                570 + (float)Math.cos(ms * .005) * 218, 45, p);
        p.setColor(Color.WHITE);
        p.setTextSize(21);
        c.drawText("512 × 1024   •   monotonic clock", 20, 880, p);
    }
}
