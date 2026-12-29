#!/usr/bin/env bash
# Local test APK only. No companion signing key or permissions.
set -euo pipefail
umask 077
out=${1:?pass a new directory}
mkdir -m 700 "$out"
out=$(realpath "$out")
mkdir "$out/dex" "$out/classes"
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-$HOME/Android/sdk}
bt="$sdk/build-tools/${ANDROID_BUILD_TOOLS:-35.0.0}"
platform="$sdk/platforms/android-${ANDROID_PLATFORM:-35}/android.jar"
"$bt/aapt2" link -o "$out/base.zip" -I "$platform" --manifest AndroidManifest.xml \
    --min-sdk-version 29 --target-sdk-version 34
javac --release 11 -cp "$platform" -d "$out/classes" MotionTrial.java ../../src/com/gta6/ifruit/Handset.java
jar cf "$out/trial.jar" -C "$out/classes" .
"$bt/d8" --release --lib "$platform" --min-api 29 --output "$out/dex" "$out/trial.jar"
(cd "$out/dex" && zip -q "$out/base.zip" classes.dex)
"$bt/zipalign" -f 4 "$out/base.zip" "$out/aligned.zip"
keytool -genkeypair -keystore "$out/test.p12" -alias trial -storepass android -keypass android \
    -keyalg RSA -keysize 2048 -validity 30 -dname "CN=iFruit Motion Trial" </dev/null
"$bt/apksigner" sign --ks "$out/test.p12" --ks-pass pass:android --out "$out/trial.apk" "$out/aligned.zip"
"$bt/apksigner" verify "$out/trial.apk"
"$bt/aapt2" dump permissions "$out/trial.apk"
