#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/.."
live_domain=${ROS_DOMAIN_ID:-64}
export ROS_DOMAIN_ID=${INO_CAMERA_REPLAY_DOMAIN_ID:-65}
if [[ "$ROS_DOMAIN_ID" == "$live_domain" ]]; then
    echo '[ERROR] 再生用の INO_CAMERA_REPLAY_DOMAIN_ID はライブ試験の ROS_DOMAIN_ID と別にしてください。' >&2
    exit 2
fi
source scripts/environment.sh
ino_sim_run /usr/bin/python3 tools/replay_view.py "$@"
