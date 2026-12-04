#!/usr/bin/env bash
set -eo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-184}
export GZ_PARTITION=${GZ_PARTITION:-ino_hybrid_${ROS_DOMAIN_ID}}
source "$ROOT/scripts/sim-environment.sh"
ino_sim_run /usr/bin/python3 "$ROOT/tools/hybrid_trials/run_reference.py" "$@"
