#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
bash "$root/scripts/build-module.sh" "${1:-}"
ctest --test-dir "${INO_SDK_BUILD_DIR:-$root/.ino-sdk-build}" --output-on-failure -R "^(${1}_scaffold|ino_sdk|ino_resident)$"
