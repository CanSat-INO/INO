"""Test the GUI build-start handshake."""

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


def prepare_tab():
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


def start_simulation(tab, sandbox, worker):
    plan = {
        "project": str(sandbox),
        "environment": "i2c_scan",
        "program": sys.executable,
        "arguments": ["-B", "-u", "-c", worker],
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
    identity = tab._build_group_identity

    if identity is not None:
        signal_build_group(identity, force=True)

    tab.stop_platformio_build()
    tab.close()
    app.processEvents()


def test_gui_handshake_starts_fast_worker():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = prepare_tab()

    try:
        start_simulation(
            tab,
            sandbox,
            "print('WORKER_EXECUTED', flush=True)",
        )

        assert pump_until(
            app,
            lambda: (
                tab.build_process.state()
                == QProcess.ProcessState.NotRunning
                and "WORKER_EXECUTED" in tab._build_log
            ),
        )

        assert tab._build_group_identity is not None
        assert not tab._build_capture_failed
        assert not tab._build_handshake_pending
        assert "PLATFORMIO_SESSION_READY" not in (
            tab._build_log
        )

        print(
            "GUIからの開始許可と高速実行: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


def test_gui_rejects_unverified_session():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = prepare_tab()

    try:
        with patch.object(
            gui,
            "capture_build_group",
            return_value=None,
        ):
            start_simulation(
                tab,
                sandbox,
                "print('MUST_NOT_EXECUTE', flush=True)",
            )

            assert pump_until(
                app,
                lambda: (
                    tab._build_capture_failed
                    and tab.build_process.state()
                    == QProcess.ProcessState.NotRunning
                ),
            )

        assert tab._build_group_identity is None
        assert not tab.build_button.isEnabled()
        assert "MUST_NOT_EXECUTE" not in tab._build_log

        print(
            "識別失敗時のGO送信禁止: PASS",
            flush=True,
        )

    finally:
        cleanup(tab, app)


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
