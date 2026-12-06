#!/usr/bin/env bash
set -euo pipefail

umask 077

TEST="$HOME/INO-cansat-lab-test"
TEST_HOME="$HOME/cansat-lab-test-home"
LAUNCHER="$HOME/.local/bin/cansat-lab-test"
SOURCE="$TEST/scripts/launch_lab_dev_wsl.sh"
BLOCKED="$TEST_HOME/.git-push-disabled"

echo "===== CanSat-lab Development Setup ====="

echo "===== ① 開発用リポジトリの確認 ====="

test -d "$TEST"
test ! -L "$TEST"
test -f "$SOURCE"

cd "$TEST"

test "$(git rev-parse --show-toplevel)" = "$TEST"

BRANCH=$(git branch --show-current)

case "$BRANCH" in
    ""|main|master)
        echo "STOP: 開発用featureブランチを使用してください"
        exit 1
        ;;
esac

echo "Branch: $BRANCH"

echo "===== ② ネットワーク分離機能の確認 ====="

command -v unshare >/dev/null

unshare --user --map-current-user --net -- true

echo "PASS: ネットワーク分離を利用可能"

echo "===== ③ テスト専用HOMEの準備 ====="

for DIR in \
    "$TEST_HOME" \
    "$TEST_HOME/.config" \
    "$TEST_HOME/.local" \
    "$TEST_HOME/.local/share" \
    "$TEST_HOME/.cache" \
    "$TEST_HOME/tmp" \
    "$TEST_HOME/runtime"
do
    if [ -L "$DIR" ]; then
        echo "STOP: シンボリックリンクを検出"
        exit 1
    fi

    if [ ! -d "$DIR" ]; then
        mkdir -m 700 "$DIR"
    fi
done

echo "PASS: テスト専用HOME準備完了"

echo "===== ④ 開発専用Python環境 ====="

unset PYTHONPATH
unset PYTHONHOME
unset PYTEST_ADDOPTS
unset PYTEST_PLUGINS

export PYTHONNOUSERSITE=1

test ! -L "$TEST/.venv"

if [ ! -e "$TEST/.venv" ]; then
    python3 -m venv "$TEST/.venv"

    "$TEST/.venv/bin/python" -m pip install \
        -r requirements-gui.txt \
        -r requirements-dev.txt
else
    echo "INFO: 既存の開発用venvを維持します"
fi

"$TEST/.venv/bin/python" -m pip check

"$TEST/.venv/bin/python" -B -c \
    'import PySide6, numpy, yaml, pytest'

echo "PASS: Python環境正常"

echo "===== ⑤ GitHubへの誤push防止 ====="

test ! -e "$BLOCKED"
test ! -L "$BLOCKED"

CURRENT=$(git config --local --get-all \
    remote.origin.pushurl || true)

if [ -z "$CURRENT" ]; then
    git config --local remote.origin.pushurl "$BLOCKED"
elif [ "$CURRENT" != "$BLOCKED" ]; then
    echo "STOP: 既存のpush先設定があります"
    exit 1
fi

git config --local push.default nothing

test "$(git remote get-url --push --all origin)" = "$BLOCKED"

echo "PASS: originへの通常pushを制限"

echo "===== ⑥ 起動コマンドの導入 ====="

mkdir -p "$HOME/.local/bin"

test ! -L "$LAUNCHER"

if [ -e "$LAUNCHER" ]; then
    if ! cmp -s "$SOURCE" "$LAUNCHER"; then
        echo "STOP: 既存ランチャーと内容が異なります"
        exit 1
    fi

    echo "INFO: 既存ランチャーを維持します"
else
    install -m 700 "$SOURCE" "$LAUNCHER"
fi

bash -n "$LAUNCHER"

echo "===== ⑦ 起動診断 ====="

"$LAUNCHER" --diagnose

echo "===== DEVELOPMENT SETUP PASS ====="

echo "起動: cansat-lab-test"
echo "診断: cansat-lab-test --diagnose"
