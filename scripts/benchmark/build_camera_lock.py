"""Prepare a separate, timestamped camera Wi-Fi lock experiment. Never edit the shipping app."""
import argparse
from pathlib import Path
import shutil

ANDROID = Path(__file__).resolve().parents[2] / 'android'


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"Review {path.name} before instrumentation")
    path.write_text(text.replace(old, new))


def copy_preview(dest):
    dest.mkdir(mode=0o700)
    for name in ["src", "res"]:
        shutil.copytree(ANDROID / name, dest / name)
    for name in ["AndroidManifest.xml", "build.sh"]:
        shutil.copyfile(ANDROID / name, dest / name)
    # A benchmark may run from a shell configured for building releases.
    # Always generate a separate key inside this new private directory.
    replace(dest / "build.sh", 'KS="${KEYSTORE:-$PWD/debug.keystore}"',
            'KS="$PWD/debug.keystore"')


def prepare(dest):
    copy_preview(dest)
    replace(dest / "build.sh", "--manifest AndroidManifest.xml ",
            "--manifest AndroidManifest.xml --debug-mode --rename-manifest-package com.gta6.ifruit.preview ")
    manifest = dest / "AndroidManifest.xml"
    replace(manifest, "    <application", '''    <uses-permission android:name="android.permission.WAKE_LOCK"/>

    <application''')
    src = dest / "src/com/gta6/ifruit"
    activity = src / "MainActivity.java"
    marker = "    private final Handler main ="
    replace(activity, marker, Path(__file__).with_name('camera_lock.java.in').read_text() + '\n' + marker)
    for statement in ("resumed = true;", "resumed = false;", "cameraMode = on;", "cameraMode = false;"):
        replace(activity, "        " + statement, "        " + statement + "\n        updateRadioTrial();")
    replace(src / "MjpegStream.java", "                        listener.onFrame(this, bmp,",
            '''                        android.util.Log.i("CameraDelay", jpeg.publishedUs() + " " +
                                android.os.SystemClock.elapsedRealtimeNanos() / 1000);
                        listener.onFrame(this, bmp,''')
    replace(src / "ClipQueue.java", "        sampled++;",
            '''        sampled++;
        android.util.Log.i("CameraStamp", source + " " + elapsedUs + " " + pts);''')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="new private preview folder")
    prepare(parser.parse_args().folder)
