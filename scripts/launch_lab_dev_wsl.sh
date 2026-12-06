#!/usr/bin/env bash
set -euo pipefail

TEST="$HOME/INO-cansat-lab-test"
TEST_HOME="$HOME/cansat-lab-test-home"
PYTHON="$TEST/.venv/bin/python"

test -x "$PYTHON"
test -d "$TEST_HOME"
test ! -L "$TEST_HOME"

cd "$TEST/tools/module_test_lab"

COMMON=(
    "PATH=/usr/bin:/bin"
    "HOME=$TEST_HOME"
    "XDG_CONFIG_HOME=$TEST_HOME/.config"
    "XDG_DATA_HOME=$TEST_HOME/.local/share"
    "XDG_CACHE_HOME=$TEST_HOME/.cache"
    "XDG_RUNTIME_DIR=$TEST_HOME/runtime"
    "TMPDIR=$TEST_HOME/tmp"
    "PYTHONNOUSERSITE=1"
    "PYTHONDONTWRITEBYTECODE=1"
    "CANSAT_LAB_TEST_MODE=1"
    "GH_PROMPT_DISABLED=1"
    "GIT_TERMINAL_PROMPT=0"
    "DBUS_SESSION_BUS_ADDRESS=unix:path=$TEST_HOME/runtime/no-session-bus"
)

ISOLATE=(
    /usr/bin/unshare
    --user
    --map-current-user
    --net
    --
)

case "${1:-}" in
    --diagnose)
        exec "${ISOLATE[@]}" \
            env -i "${COMMON[@]}" \
            "$PYTHON" -B -c '
import socket
from pathlib import Path
import project_store
from PySide6.QtCore import QSettings

home = Path.home()
data = project_store.base_dir()
settings = Path(
    QSettings("CanSat-INO", "Lab").fileName()
)

assert data.is_relative_to(home)
assert settings.is_relative_to(home)
assert set(
    name for _, name in socket.if_nameindex()
) == {"lo"}

print("HOME:", home)
print("DATA:", data)
print("Qt settings:", settings)
print("Network interfaces:", socket.if_nameindex())
print("PASS: TEST LAUNCHER DIAGNOSTICS")
'
        ;;
    --help|-h)
        echo "cansat-lab-test             開発版を起動"
        echo "cansat-lab-test --diagnose  分離環境を確認"
        exit 0
        ;;
    "")
        ;;
    *)
        echo "ERROR: 不明な起動オプション"
        exit 1
        ;;
esac

if [[ ! "${DISPLAY:-}" =~ ^:[0-9]+(\.[0-9]+)?$ ]]; then
    echo "STOP: ローカルGUIのDISPLAYを確認できません"
    exit 1
fi

echo "===== CanSat-lab DEVELOPMENT MODE ====="
echo "Data: $TEST_HOME/cansat_module_lab_data"
echo "Network: isolated"

exec "${ISOLATE[@]}" \
    env -i "${COMMON[@]}" \
    DISPLAY="$DISPLAY" \
    QT_QPA_PLATFORM=xcb \
    "$PYTHON" -u -X faulthandler \
    "$TEST/tools/module_test_lab/app.py"
