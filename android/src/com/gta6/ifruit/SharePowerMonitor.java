package com.gta6.ifruit;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Build;
import android.os.SystemClock;

/** Lives only during the projection grant. No sampling on the frame or network threads. */
final class SharePowerMonitor extends BroadcastReceiver {
    private final ShareBattery session = new ShareBattery();
    private final IntentFilter battery = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
    private boolean registered, done;
    private long next;

    void start(Context context) {
        IntentFilter filter = new IntentFilter(Intent.ACTION_POWER_CONNECTED);
        filter.addAction(Intent.ACTION_BATTERY_CHANGED);
        try {
            Intent state = Build.VERSION.SDK_INT >= 33
                    ? context.registerReceiver(this, filter, Context.RECEIVER_NOT_EXPORTED)
                    : context.registerReceiver(this, filter);
            registered = true;
            check(state);
            sample(context);
        } catch (RuntimeException unavailable) {
            disable();
        }
    }

    @Override public void onReceive(Context context, Intent intent) {
        check(intent);
    }

    private void disable() {
        done = true;
        session.unknown();
    }

    private void check(Intent intent) {
        if (intent == null) {
            disable();
        } else if (Intent.ACTION_POWER_CONNECTED.equals(intent.getAction())
                || intent.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0) {
            session.powered();
            done = true;
        } else if (!intent.hasExtra(BatteryManager.EXTRA_PLUGGED)
                || intent.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
                != BatteryManager.BATTERY_STATUS_DISCHARGING) {
            disable();
        }
    }

    void tick(Context context, long now) {
        if (!done && now >= next) sample(context);
    }

    private void sample(Context context) {
        if (done) return;
        try {
            // Also check the sticky state at the endpoints in case a broadcast is queued.
            check(context.registerReceiver(null, battery));
            if (done) return;
            BatteryManager manager = context.getSystemService(BatteryManager.class);
            long energy = manager.getLongProperty(BatteryManager.BATTERY_PROPERTY_ENERGY_COUNTER);
            int charge = manager.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER);
            long now = SystemClock.elapsedRealtime();
            session.sample(now, energy, charge);
            next = now + 10_000;
        } catch (RuntimeException unavailable) {
            disable();
        }
    }

    String finish(Context context) {
        sample(context);
        if (registered) context.unregisterReceiver(this);
        return session.report();
    }
}
