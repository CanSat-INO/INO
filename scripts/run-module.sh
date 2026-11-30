#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in main|drive|camera) ;; *) echo "Usage: $0 main|drive|camera [template|example|combined-example]" >&2; exit 2;; esac
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
binary="${INO_SDK_BUILD_DIR:-$root/.ino-sdk-build}/ino_module"
if [[ ! -x "$binary" ]]; then
    echo "Build first with bash scripts/build-module.sh $1" >&2
    exit 1
fi
exec python3 "$root/examples/module_adapters/resident.py" "$1" "$binary" "${2:-template}"
