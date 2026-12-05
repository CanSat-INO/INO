#!/usr/bin/env bash
set -eo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$root/scripts/ros-environment.sh"
if [[ -d /mnt/wslg && -n "${DISPLAY:-}" ]]; then
    export QT_QPA_PLATFORM=xcb
fi
exec /usr/bin/python3 "$root/tools/hybrid_trials/replay_air.py" "$@"
