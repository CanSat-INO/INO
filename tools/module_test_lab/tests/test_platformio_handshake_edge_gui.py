"""Test GUI handshake routing and failure handling."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui
from platformio_build_group import signal_build_group


def pump_until(app, condition, seconds=6):
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        app.processEvents()

        if condition():
            return True

        time.sleep(0.01)

    return False


def create_tab():
    tab = gui.PlatformIOProjectTab()

    sandbox = (
        Path.home()
        / "INO-regulus-platformio-build-sandbox"
    )

    assert (sandbox / "platformio.ini").is_file()

    tab.path_edit.setText(str(sandbox))
    tab.refresh_profiles()

    index = tab.env_combo.findData("i2c_scan")
    assert index >= 0
    tab.env_combo.setCurrentIndex(index)

    return tab, sandbox


def create_fake_pio(tmp_path):
    """Create a harmless executable named pio."""
    program = tmp_path / "pio"

    program.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "print('FAKE_PIO_EXECUTED', flush=True)\n"
        "print('ARGS', *sys.argv[1:], flush=True)\n",
        encoding="utf-8",
    )

    program.chmod(0o700)

    return program


def start_fake_build(tab, sandbox, program):
    plan = {
        "project": str(sandbox),
        "environment": "i2c_scan",
        "program": str(program),
        "arguments": [
            "run",
            "-d",
            str(sandbox),
            "-e",
            "i2c_scan",
        ],
        "core_dir": str(Path.home()),
        "upload": False,
    }

    with patch.object(
        gui,
        "prepare_build",
        return_value=plan,
    ), patch.object(
        QMessageBox,
        "question",
        return_value=QMessageBox.StandardButton.Yes,
    ):
        tab.start_platformio_build()


def cleanup(tab, app):
    identity = tab._build_group_identity

    if identity is not None:
        signal_build_group(identity, force=True)

    tab.stop_platformio_build()
    tab.close()
    app.processEvents()


def test_pio_run_automatically_uses_handshake(tmp_path):
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()
    program = create_fake_pio(tmp_path)

    try:
        start_fake_build(tab, sandbox, program)

        assert pump_until(
            app,
            lambda: (
                tab.build_process.state()
                == QProcess.ProcessState.NotRunning
                and "FAKE_PIO_EXECUTED" in tab._build_log
            ),
        )

        assert tab._build_group_identity is not None
        assert not tab._build_capture_failed
        assert not tab._build_handshake_pending

        assert "PLATFORMIO_SESSION_READY" not in (
            tab._build_log
        )

        assert "ARGS run -d" in tab._build_log

        print(
            "pio run自動ハンドシェイク: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


def test_cancel_just_before_go(tmp_path):
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()
    program = create_fake_pio(tmp_path)
    ready_received = []

    original = tab._accept_build_handshake

    def cancel_at_ready(line):
        ready_received.append(line)

        # 準備完了メッセージを受け取った瞬間、
        # GOを送信するより前にキャンセルする。
        tab.cancel_platformio_build()
        original(line)

    tab._accept_build_handshake = cancel_at_ready

    try:
        start_fake_build(tab, sandbox, program)

        assert pump_until(
            app,
            lambda: (
                bool(ready_received)
                and tab.build_process.state()
                == QProcess.ProcessState.NotRunning
            ),
        )

        assert ready_received
        assert tab._build_capture_failed
        assert not tab._build_handshake_pending

        # GOを送っていないので模擬ビルドは
        # 実行されていないはず。
        assert "FAKE_PIO_EXECUTED" not in (
            tab._build_log
        )

        assert not tab.build_button.isEnabled()

        print(
            "GO送信直前のキャンセル: PASS",
            flush=True,
        )
        print(
            "未許可ビルドの実行防止: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


def test_handshake_timeout_is_fail_closed():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()

    try:
        # 実際のプロセスを起動せず、
        # 準備完了を受け取れなかった状態を再現。
        tab._build_handshake_pending = True
        tab._build_capture_generation = 10

        # 古い世代のタイムアウトは無視。
        tab._handshake_timeout(9)

        assert tab._build_handshake_pending
        assert not tab._build_capture_failed

        # 現在の世代がタイムアウトした場合。
        tab._handshake_timeout(10)

        assert not tab._build_handshake_pending
        assert tab._build_capture_failed
        assert not tab.build_button.isEnabled()

        assert "タイムアウト" in (
            tab.build_status.text()
        )

        print(
            "古いタイムアウト通知の無視: PASS",
            flush=True,
        )
        print(
            "識別タイムアウト時の安全制限: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
