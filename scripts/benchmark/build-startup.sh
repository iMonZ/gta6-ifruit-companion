#!/usr/bin/env bash
# Build timing probes in a disposable tree. Never edit the release sources or APK.
set -euo pipefail
umask 077
if [[ $# != 1 && ( $# != 2 || ${2:-} != --fallback ) ]]; then
    echo "Usage: bash scripts/benchmark/build-startup.sh NEW_DIRECTORY [--fallback]" >&2
    exit 2
fi
mkdir -- "$1"
out=$(realpath -- "$1")
cd "$(dirname "$0")/../.."
root=$PWD
native=pengvin/ifruit-companion/native
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
git archive HEAD android/{AndroidManifest.xml,build.sh,src,res} "$native" |
    tar -x -C "$scratch"
cd "$scratch"
git apply --ignore-space-change "$root/scripts/benchmark/startup-probes.patch"
grep -q -- '--rename-manifest-package com.gta6.ifruit.preview' android/build.sh
grep -q 'println("trace"' "$native/datagram.go"
if [[ ${2:-} == --fallback ]]; then
    git apply --ignore-space-change "$root/scripts/benchmark/fallback-probes.patch"
    grep -q 'number == 85' android/src/com/gta6/ifruit/ShareDatagram.java
fi
unset KEYSTORE
bash android/build.sh
(cd "$native" && go build -o "$out/timing-relay" .)
cp android/iFruitCompanion.apk "$out/timing-preview.apk"
