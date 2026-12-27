package com.gta6.ifruit;

import android.view.KeyEvent;

/** Take one photo on key down. Only consume the rest of that same physical press. */
final class VolumeShutter {
    enum Result { PASS, CONSUME, TAKE }

    private final long[] heldSince = {-1, -1};

    static boolean ready(PhoneSession session, long route, long downUptime, long now) {
        return session != null && session.acceptsGesture(downUptime)
                && session.allowsCamera(route, now, now, 0);
    }

    Result key(int code, int action, long downUptime, int repeats, boolean ready) {
        int index;
        if (code == KeyEvent.KEYCODE_VOLUME_UP) index = 0;
        else if (code == KeyEvent.KEYCODE_VOLUME_DOWN) index = 1;
        else return Result.PASS;

        // The capture prompt can cover the viewfinder before key up. A missing
        // key up on focus loss must never claim a new press outside the camera.
        boolean owned = heldSince[index] == downUptime;
        if (action == KeyEvent.ACTION_UP) {
            if (owned) heldSince[index] = -1;
            return owned ? Result.CONSUME : Result.PASS;
        }
        if (action != KeyEvent.ACTION_DOWN) return Result.PASS;
        if (owned) return Result.CONSUME;
        if (repeats != 0) return Result.PASS;
        heldSince[index] = ready ? downUptime : -1;
        return ready ? Result.TAKE : Result.PASS;
    }
}
