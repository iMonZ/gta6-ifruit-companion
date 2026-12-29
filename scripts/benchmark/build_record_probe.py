"""Add bounded numerical recording diagnostics to a disposable control preview."""
import argparse
from pathlib import Path

import build_control_probe
from build_camera_lock import replace


def prepare(dest):
    build_control_probe.prepare(dest)
    app = dest / "src/com/gta6/ifruit"
    queue = app / "ClipQueue.java"
    # One row per received image. Record on admission, then mark those selected
    # for encoding. Emit batches only after drain, never on the network thread.
    replace(queue, "    int received, timed,", """
    private final long[] timeline = new long[4096 * 3];

    synchronized void reportTimeline() {
        for (int i = 0; i < Math.min(received, timeline.length / 3); i += 32) {
            StringBuilder line = new StringBuilder("samples ").append(route).append(' ').append(i);
            for (int j = i * 3; j < Math.min(Math.min(received, i + 32) * 3, timeline.length); j++)
                line.append(' ').append(timeline[j]);
            android.util.Log.i("IFRecord", line.toString());
        }
    }

    int received, timed,""")
    replace(queue, "        received++;", """
        int index = received++ * 3;
        if (index < timeline.length) {
            timeline[index] = frame.publishedUs();
            timeline[index + 1] = elapsedUs;
            timeline[index + 2] = -1;
        }""")
    replace(queue, "        sampled++;", """        sampled++;
        if (index < timeline.length) timeline[index + 2] = pts;""")
    replace(app / "CameraClip.java", "                encoded = output.count;",
            """                encoded = output.count;
                if (frames == null) queue.reportTimeline();""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    prepare(parser.parse_args().dest)
