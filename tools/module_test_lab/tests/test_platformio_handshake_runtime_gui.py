"""Runtime failure tests for the PlatformIO GUI handshake."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui


def pump_until(app, condition, seconds=8):
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        app.processEvents()

        if condition():
            return True

        time.sleep(0.01)

    return False


def prepare_tab():
    app = QApplication.instance() or QApplication([])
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

    return app, tab, sandbox


def start_mock(tab, sandbox, marker):
    plan = {
        "project": str(sandbox),
        "environment": "i2c_scan",
        "program": sys.executable,
        "arguments": [
            "-B",
            "-u",
            "-c",
            f"print({marker!r}, flush=True)",
        ],
        "core_dir": str(Path.home()),
        "upload": False,
        "session_handshake": True,
    }

    with patch.object(
        gui, "prepare_build", return_value=plan
    ), patch.object(
        QMessageBox,
        "question",
        return_value=QMessageBox.StandardButton.Yes,
    ):
        tab.start_platformio_build()


def cleanup(tab, app):
    tab.stop_platformio_build()
    tab.close()
    app.processEvents()


def test_failed_to_start_clears_pending(tmp_path):
    app, tab, sandbox = prepare_tab()

    try:
        missing = str(
            tmp_path / "nonexistent-python-executable"
        )

        # GUIが使用する起動実行ファイルを
        # この呼び出し中だけ存在しないパスに変更。
        with patch.object(gui.sys, "executable", missing):
            start_mock(
                tab,
                sandbox,
                "MUST_NOT_EXECUTE_START_FAILURE",
            )

        assert pump_until(
            app,
            lambda: (
                tab.build_process.state()
                == QProcess.ProcessState.NotRunning
                and not tab._build_handshake_pending
            ),
            seconds=5,
        )

        assert not tab._build_capture_failed
        assert tab._build_group_identity is None

        assert "ビルド起動エラー" in (
            tab.build_status.text()
        )

        print(
            "起動失敗後の待機状態解除: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


def test_real_qt_timeout_stops_unapproved_build():
    app, tab, sandbox = prepare_tab()
    ready_messages = []

    # READYは受信するが、GOを送らない状態を模擬。
    # Qtの実際の5秒タイマーを発火させる。
    tab._accept_build_handshake = (
        lambda line: ready_messages.append(line)
    )

    try:
        start_mock(
            tab,
            sandbox,
            "MUST_NOT_EXECUTE_TIMEOUT",
        )

        assert pump_until(
            app,
            lambda: bool(ready_messages),
            seconds=4,
        )

        assert tab._build_handshake_pending

        # _handshake_timeout() を直接呼ばず、
        # QtのQTimerが実際に発火するのを待つ。
        assert pump_until(
            app,
            lambda: (
                tab._build_capture_failed
                and tab.build_process.state()
                == QProcess.ProcessState.NotRunning
            ),
            seconds=9,
        )

        assert not tab._build_handshake_pending
        assert tab._build_group_identity is None
        assert not tab.build_button.isEnabled()

        assert "MUST_NOT_EXECUTE_TIMEOUT" not in (
            tab._build_log
        )

        print(
            "Qtの実タイムアウト: PASS",
            flush=True,
        )
        print(
            "未承認ビルドの実行防止: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


def test_shutdown_stops_waiting_runner():
    app, tab, sandbox = prepare_tab()
    ready_messages = []

    tab._accept_build_handshake = (
        lambda line: ready_messages.append(line)
    )

    try:
        start_mock(
            tab,
            sandbox,
            "MUST_NOT_EXECUTE_SHUTDOWN",
        )

        assert pump_until(
            app,
            lambda: bool(ready_messages),
            seconds=4,
        )

        assert (
            tab.build_process.state()
            == QProcess.ProcessState.Running
        )

        assert tab._build_handshake_pending

        # QApplication.aboutToQuitに接続されている
        # 停止処理と同じメソッドを実行する。
        tab.stop_platformio_build()
        app.processEvents()

        assert (
            tab.build_process.state()
            == QProcess.ProcessState.NotRunning
        )

        assert "MUST_NOT_EXECUTE_SHUTDOWN" not in (
            tab._build_log
        )

        print(
            "終了処理による待機プロセス停止: PASS",
            flush=True,
        )
        print(
            "GO送信前の実行防止: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
