"""Build-tree overlay for measuring return pictures after Android controls. No shipping edits."""
import argparse
import shutil
from pathlib import Path

from build_camera_lock import ANDROID, replace


def prepare(dest):
    dest.mkdir(mode=0o700)
    for name in ("src", "res"):
        shutil.copytree(ANDROID / name, dest / name)
    for name in ("AndroidManifest.xml", "build.sh"):
        shutil.copyfile(ANDROID / name, dest / name)
    replace(dest / "build.sh", "--manifest AndroidManifest.xml ",
            "--manifest AndroidManifest.xml --rename-manifest-package com.gta6.ifruit.preview ")
    app = dest / "src/com/gta6/ifruit"
    activity = app / "MainActivity.java"
    # Only log route transitions. Never log URLs, touch coordinates, images or text.
    replace(activity, "    private static final class Frame {", """
    private long probeStatus = -1, probeStage = -1;
    private int probeCamera = -1;
    static void traceControl(String event, long route, long detail) {
        long uptime = android.os.SystemClock.uptimeMillis();
        android.util.Log.i("IFControl", event + " " + uptime + " " + route + " " + detail);
    }

    private static final class Frame {
        final long decoded = android.os.SystemClock.uptimeMillis();""")
    anchor = "        boolean changed = current.updateStatus(s, now());"
    replace(activity, anchor, anchor + """
        int mode = s.camera ? 1 : 0;
        if (probeStatus != s.routeId || probeCamera != mode) {
            traceControl("status", s.routeId, mode);
            probeStatus = s.routeId;
            probeCamera = mode;
        }""")
    anchor = "        if (event.getActionMasked() == MotionEvent.ACTION_DOWN) restoredTicket = false;"
    replace(activity, anchor, """        if (displayed != null && session != null && hasWindowFocus()) {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_UP
                    || action == MotionEvent.ACTION_CANCEL)
                traceControl(action == MotionEvent.ACTION_DOWN ? "down" :
                    action == MotionEvent.ACTION_UP ? "up" : "cancel",
                    displayed.route, event.getEventTime());
        }
""" + anchor)
    anchor = "        screen.setFrame(next.image, current.routePresented() ? null : () -> {"
    replace(activity, anchor, """        screen.probeRoute = next.route;
        screen.probeDecoded = next.decoded;
        if (probeStage != next.route) {
            long route = next.route;
            probeStage = route;
            traceControl("stage", route, next.decoded);
            if (screen.isHardwareAccelerated()) {
                screen.getViewTreeObserver().registerFrameCommitCallback(() ->
                    traceControl("commit", route, screen.probeDrawn));
            }
        }
""" + anchor)
    screen = app / "PhoneScreen.java"
    anchor = "    private Runnable afterDraw;"
    replace(screen, anchor, anchor + """
    long probeRoute, probeDecoded, probeDrawn = -1;""")
    anchor = "        canvas.drawBitmap(frame, null, bounds, paint);"
    replace(screen, anchor, anchor + """
        if (probeRoute != probeDrawn) {
            probeDrawn = probeRoute;
            MainActivity.traceControl("draw", probeRoute, probeDecoded);
        }""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    prepare(parser.parse_args().dest)
