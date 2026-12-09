#!/usr/bin/env bash
# Run the checkout's Main controller against repeatable simulated sensor inputs.
set -euo pipefail
usage() {
    echo "Usage: bash scripts/simulate-main.sh [scenario]"
    echo "Default: sensor-faults, seed 27. Other scenarios: crane, no-release, soft-landing."
}
if [[ ${1:-} == --help && $# == 1 ]]; then usage; exit 0; fi
if (( $# > 1 )); then usage >&2; exit 2; fi

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$root/logs/simulations"
run_dir="$(mktemp -d "$root/logs/simulations/main-XXXXXXXX")"
out="$run_dir/trial"
scenario="${1:-sensor-faults}"
printf 'SDK Main | %s | seed 27\n保存先: %s\n' "$scenario" "$out"
/usr/bin/python3 "$root/tools/sim_trials/run.py" --controller sdk \
    --scenario "$scenario" --seed 27 --plot --out "$out"
/usr/bin/python3 - "$out/result.json" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
for key, label in (("descent_detected", "降下判定"), ("landing_confirmed", "着地確定")):
    first = result["evaluation"][key]["first_s"]
    print(f"{label}: {first:.2f} s" if first is not None else f"{label}: 判定なし")
print(f"禁止された出力要求: {result['unsafe_requests']} 件")
PY
printf '時系列グラフ: %s/timeseries.png\n試験結果: %s/result.json\n' "$out" "$out"
