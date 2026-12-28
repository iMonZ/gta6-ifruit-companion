#!/usr/bin/env bash
# Read one publication/arrival trace from stdin. Optionally use an older ClipQueue.java.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
sdk="${ANDROID_HOME:-$HOME/Android/sdk}/platforms/android-${ANDROID_PLATFORM:-35}/android.jar"
tmp=$(mktemp -d)
trap 'find "$tmp" -delete' EXIT
queue=${1:-$root/android/src/com/gta6/ifruit/ClipQueue.java}
if [[ -n ${1:-} ]] && ! grep -q 'class Anchor ' "$queue"; then
  # Older queues predate the stop or preview clock API. Compile against a
  # matching harness, without modifying this checkout or the supplied source.
  rev=5c33fd8eb823156cf3593558b48b09187065729b
  if grep -q 'class Clock ' "$queue"; then rev=8a1a8bcd8ba6e185555b04903165f07474f1a2cc; fi
  git -C "$root" archive "$rev" \
    android/src android/tests/transport/TransportTest.java scripts/benchmark/CameraTimeline.java |
    tar -xf - -C "$tmp"
  root=$tmp
fi
src="$root/android/src/com/gta6/ifruit"
javac --release 11 -classpath "$sdk" -d "$tmp" \
  "$src"/{Handset,CompanionClient,MjpegStream,SourceCopy,ClipPolicy,HttpWire,ShareStats,ShareWire,ShareDatagram,ShareTransport,PhoneSession,PhonePrompt,PhoneSound,WsClient}.java \
  "$queue" "$root/android/tests/transport/TransportTest.java" \
  "$root/scripts/benchmark/CameraTimeline.java"
java -ea -cp "$tmp:$sdk" com.gta6.ifruit.CameraTimeline
