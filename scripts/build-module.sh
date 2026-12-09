#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in main|drive|camera) ;; *) echo "Usage: $0 main|drive|camera" >&2; exit 2;; esac
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
build="${INO_SDK_BUILD_DIR:-$root/.ino-sdk-build}"
cmake -S "$root/cansat/development" -B "$build"
targets=("${1}_scaffold" ino_module ino_sdk_test)
if [[ "$1" == drive ]]; then targets+=(ino_drive_kinematics_test); fi
cmake --build "$build" --target "${targets[@]}"
