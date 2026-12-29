package com.gta6.ifruit.testgrid;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.WindowManager;

/** Optional matched playback / projection gauge. Only measures the visible test player. */
final class PlaybackGauge extends BroadcastReceiver implements Runnable {
    private final Activity activity;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final BatteryManager battery;
    private int powered, frames, temperature;
    private long start;

    PlaybackGauge(Activity activity) {
        this.activity = activity;
        battery = activity.getSystemService(BatteryManager.class);
        WindowManager.LayoutParams params = activity.getWindow().getAttributes();
        params.screenBrightness = .22f;
        activity.getWindow().setAttributes(params);
    }

    void frame() { frames++; }

    void resume() {
        IntentFilter filter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
        filter.addAction(Intent.ACTION_POWER_CONNECTED);
        powered = 0;
        frames = 0;
        Intent sticky = Build.VERSION.SDK_INT >= 33
                ? activity.registerReceiver(this, filter, Context.RECEIVER_NOT_EXPORTED)
                : activity.registerReceiver(this, filter);
        onReceive(activity, sticky);
        start = SystemClock.elapsedRealtime();
        handler.post(this);
    }

    void pause() {
        handler.removeCallbacks(this);
        activity.unregisterReceiver(this);
    }

    @Override public void onReceive(Context context, Intent state) {
        if (state == null || !Intent.ACTION_BATTERY_CHANGED.equals(state.getAction())
                || state.getIntExtra(BatteryManager.EXTRA_PLUGGED, -1) != 0
                || state.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
                        != BatteryManager.BATTERY_STATUS_DISCHARGING) powered = 1;
        if (state != null) temperature = state.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1);
    }

    @Override public void run() {
        long now = SystemClock.elapsedRealtime();
        long energy = battery.getLongProperty(BatteryManager.BATTERY_PROPERTY_ENERGY_COUNTER);
        int charge = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER);
        int current = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW);
        Log.i("GridGauge", start + " " + now + " " + frames + " " + powered + " "
                + charge + " " + energy + " " + current + " " + temperature);
        handler.postDelayed(this, 5000);
    }
}
