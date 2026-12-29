package com.gta6.ifruit;

import android.app.Activity;
import android.graphics.Typeface;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** Guided handheld measurement. Only relative changes are written to private storage. */
public final class MotionTrial extends Activity implements SensorEventListener {
    private static final int[] END = {3, 6, 8, 10, 12, 14, 15, 17, 18, 20, 22, 24, 26, 29};
    private static final String[] STEP = {"Get ready", "Hold still", "Turn right", "Hold still",
            "Back to centre", "Hold still", "Turn left", "Hold still", "Back to centre",
            "Hold still", "Tilt up", "Hold still", "Back to level", "Hold still"};
    private final float[] matrix = new float[9];
    private final Handset.Gyro horizontal = new Handset.Gyro(), vertical = new Handset.Gyro();
    private SensorManager sensors;
    private Sensor rotation;
    private TextView title, cue, detail, next;
    private ProgressBar progress;
    private Button start;
    private StringBuilder trace;
    private long origin, last;
    private float yaw, pitch;
    private int count, stage;
    private LinearLayout panel;

    private TextView label(int size, int color) {
        TextView text = new TextView(this);
        text.setTextSize(size);
        text.setTextColor(color);
        text.setGravity(Gravity.CENTER);
        text.setPadding(0, 18, 0, 18);
        panel.addView(text, -1, -2);
        return text;
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setBackgroundColor(0xff101327);
        panel.setPadding(48, 32, 48, 32);
        ScrollView page = new ScrollView(this);
        page.setFillViewport(true);
        page.addView(panel, -1, -2);
        setContentView(page);
        title = label(16, 0xffc1bbff);
        cue = label(34, 0xff80f6d3);
        cue.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        cue.setTypeface(Typeface.DEFAULT_BOLD);
        detail = label(18, 0xfffafaff);
        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(1000);
        panel.addView(progress, -1, -2);
        next = label(17, 0xffc1bbff);
        start = new Button(this);
        start.setText("Start  •  29 seconds");
        start.setOnClickListener(v -> begin());
        panel.addView(start, -1, -2);
        sensors = getSystemService(SensorManager.class);
        rotation = sensors.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR);
        if (rotation == null) rotation = sensors.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR);
        title.setText("CAMERA PRO   /   MOTION TEST");
        cue.setText("Hold upright");
        detail.setText("Hold the phone like a camera. Turn gently from the waist and follow each cue. A small turn is enough.");
        next.setText("Motion only  •  No camera or network");
        if (rotation == null) {
            start.setEnabled(false);
            detail.setText("No rotation sensor available");
        }
        if (file().exists()) done();
    }

    private File file() { return new File(getFilesDir(), "motion.csv"); }

    private void begin() {
        last = count = stage = 0;
        trace = new StringBuilder("elapsed_ns,delivery_ns,dt_ns,dx,dy,weight,filtered_x,filtered_y,cue\n");
        origin = SystemClock.elapsedRealtimeNanos();
        horizontal.reset();
        vertical.reset();
        if (!sensors.registerListener(this, rotation, SensorManager.SENSOR_DELAY_GAME, 0)) {
            trace = null;
            detail.setText("Sensor registration failed");
            return;
        }
        panel.setKeepScreenOn(true);
        start.setVisibility(Button.GONE);
        tick.run();
    }

    private final Runnable tick = new Runnable() {
        public void run() {
            long ms = (SystemClock.elapsedRealtimeNanos() - origin) / 1000000;
            while (stage < END.length && ms >= END[stage] * 1000L) stage++;
            if (stage == END.length) {
                finishTrial(true);
                return;
            }
            int from = stage == 0 ? 0 : END[stage - 1];
            long left = END[stage] * 1000L - ms;
            title.setText("MOTION TEST   /   " + (29 - ms / 1000) + " s left");
            cue.setText(STEP[stage]);
            boolean still = STEP[stage].equals("Hold still");
            cue.setTextColor(still ? 0xfffafaff : 0xff80f6d3);
            String hint = stage == 0 ? "Look straight ahead" : still ? "Stay here"
                    : stage == 6 || stage == 8 ? "One smooth, quick turn"
                    : stage == 10 ? "Aim slightly higher" : "Move smoothly";
            detail.setText(hint + "  ·  " + ((left + 999) / 1000) + " s");
            next.setText(stage + 1 == END.length ? "Almost done" : "Next   •   " + STEP[stage + 1]);
            progress.setProgress((int)(left / (END[stage] - from)));
            panel.postDelayed(this, 50);
        }
    };

    private void finishTrial(boolean complete) {
        panel.removeCallbacks(tick);
        sensors.unregisterListener(this);
        panel.setKeepScreenOn(false);
        if (complete && count > 100) {
            try {
                File pending = new File(getFilesDir(), "motion.tmp");
                Files.write(pending.toPath(), trace.toString().getBytes(StandardCharsets.UTF_8));
                Files.move(pending.toPath(), file().toPath());
                done();
            } catch (IOException e) {
                complete = false;
            }
        } else complete = false;
        trace = null;
        if (!complete) {
            cue.setText("Try again");
            detail.setText("Keep this test open and the phone upright.");
            start.setVisibility(Button.VISIBLE);
        }
    }

    private void done() {
        title.setText("CAMERA PRO   /   MOTION TEST");
        cue.setText("Done");
        detail.setText("You can put the phone down.");
        next.setText("Saved on this phone");
        progress.setProgress(1000);
        start.setVisibility(Button.GONE);
    }

    @Override protected void onPause() {
        if (trace != null) finishTrial(false);
        super.onPause();
    }

    @Override public void onSensorChanged(SensorEvent e) {
        if (trace == null || e.timestamp < origin || e.timestamp <= last) return;
        SensorManager.getRotationMatrixFromVector(matrix, e.values);
        float z = Math.max(-1, Math.min(1, -matrix[8]));
        float y = (float)Math.atan2(-matrix[5], -matrix[2]);
        float p = (float)Math.asin(z);
        float dx = y - yaw, dy = p - pitch;
        if (dx > Math.PI) dx -= (float)(2 * Math.PI);
        if (dx < -Math.PI) dx += (float)(2 * Math.PI);
        long ns = e.timestamp - last;
        yaw = y;
        pitch = p;
        last = e.timestamp;
        if (count++ == 0) return;
        float dt = ns * 1e-9f, weight = Handset.yawWeight(z);
        float x = 0, v = 0;
        if (Math.abs(dx) > .7f || Math.abs(dy) > .7f || dt > .2f) {
            horizontal.reset();
            vertical.reset();
        } else {
            x = horizontal.step(dx * weight, dt);
            v = vertical.step(dy, dt);
        }
        trace.append(e.timestamp - origin).append(',').append(SystemClock.elapsedRealtimeNanos() - origin)
                .append(',').append(ns).append(',').append(dx).append(',').append(dy).append(',')
                .append(weight).append(',').append(x).append(',').append(v).append(',').append(stage).append('\n');
    }

    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}
}
