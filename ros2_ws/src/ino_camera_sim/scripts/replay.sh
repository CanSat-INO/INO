#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/.."
source scripts/environment.sh
ino_sim_run /usr/bin/python3 tools/replay_view.py "$@"
