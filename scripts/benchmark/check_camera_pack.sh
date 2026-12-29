#!/usr/bin/env bash
set -euo pipefail
umask 077
export IFRUIT_PACK_SOURCE
IFRUIT_PACK_SOURCE=$(realpath -e "${1:?Expected a length-prefixed camera JPEG archive}")
test -f "$IFRUIT_PACK_SOURCE"
cd "$(dirname "$0")/../.."
scratch=$(mktemp -d)
trap 'find "$scratch" -delete' EXIT
export IFRUIT_PACK_OUTPUT="$scratch/packed"
native=pengvin/ifruit-companion/native
python3 - "$native" >"$scratch/overlay.json" <<'PY'
from pathlib import Path
import json, sys
print(json.dumps({"Replace": {str(Path(sys.argv[1], 'archive_test.go').resolve()):
                              str(Path('scripts/benchmark/camera_pack_test.go.in').resolve())}}))
PY
(cd "$native" && go test -count=1 -overlay="$scratch/overlay.json" -v -run '^TestPackArchive$' .)
sdk="${ANDROID_HOME:-$HOME/Android/sdk}/platforms/android-${ANDROID_PLATFORM:-35}/android.jar"
javac --release 11 -classpath "$sdk" -d "$scratch" \
    android/src/com/gta6/ifruit/{Handset,CompanionClient,MjpegStream,SourceCopy,ClipQueue,ClipPolicy,HttpWire,ShareStats,ShareWire,ShareDatagram,ShareTransport,PhoneSession,PhonePrompt,PhoneSound,WsClient}.java \
    android/tests/transport/PackArchive.java
java -classpath "$scratch:$sdk" com.gta6.ifruit.PackArchive "$IFRUIT_PACK_SOURCE" "$IFRUIT_PACK_OUTPUT"
