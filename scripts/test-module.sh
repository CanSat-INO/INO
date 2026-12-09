#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
bash "$root/scripts/build-module.sh" "${1:-}"
tests="${1}_scaffold|ino_sdk|ino_resident"
if [[ "$1" == drive ]]; then tests+="|ino_drive_kinematics"; fi
ctest --test-dir "${INO_SDK_BUILD_DIR:-$root/.ino-sdk-build}" --output-on-failure -R "^($tests)$"
