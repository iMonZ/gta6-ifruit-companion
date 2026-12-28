#!/usr/bin/env bash
# Read one publication/arrival trace from stdin. Optionally use an older ClipQueue.java.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
src="$root/android/src/com/gta6/ifruit"
sdk="${ANDROID_HOME:-$HOME/Android/sdk}/platforms/android-${ANDROID_PLATFORM:-35}/android.jar"
tmp=$(mktemp -d)
trap 'find "$tmp" -delete' EXIT
javac --release 11 -classpath "$sdk" -d "$tmp" \
  "$src"/{Handset,CompanionClient,MjpegStream,SourceCopy,ClipPolicy,HttpWire,ShareStats,ShareWire,ShareDatagram,ShareTransport,PhoneSession,PhonePrompt,PhoneSound,WsClient}.java \
  "${1:-$src/ClipQueue.java}" "$root/android/tests/transport/TransportTest.java" \
  "$root/scripts/benchmark/CameraTimeline.java"
java -ea -cp "$tmp:$sdk" com.gta6.ifruit.CameraTimeline
