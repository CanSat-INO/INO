"""GUI cleanup tests for isolated PlatformIO build groups."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui
from platformio_build_group import (
    group_members,
    signal_build_group,
)


WORKER = """
import subprocess
import sys
import time

child_code = (
    "import signal,time;"
    "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
    "print('CHILD_READY',flush=True);"
    "time.sleep(12)"
)

child = subprocess.Popen(
    [sys.executable, "-B", "-u", "-c", child_code],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    text=True,
)

assert child.stdout.readline().strip() == "CHILD_READY"
print("READY", flush=True)
time.sleep(12)
"""


def pump(app, condition, seconds=5):
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        app.processEvents()

        if condition():
            return True

        time.sleep(0.01)

    return False


def start_build(app):
    tab = gui.PlatformIOProjectTab()
    sandbox = (
        Path.home() / "INO-regulus-platformio-build-sandbox"
    )

    assert (sandbox / "platformio.ini").is_file()

    tab.path_edit.setText(str(sandbox))
    tab.refresh_profiles()

    index = tab.env_combo.findData("i2c_scan")
    assert index >= 0
    tab.env_combo.setCurrentIndex(index)

    plan = {
        "project": str(sandbox),
        "environment": "i2c_scan",
        "program": sys.executable,
        "arguments": ["-B", "-u", "-c", WORKER],
        "core_dir": str(Path.home()),
        "upload": False,
    }

    with patch.object(
        gui, "prepare_build", return_value=plan
    ), patch.object(
        QMessageBox, "question",
        return_value=QMessageBox.StandardButton.Yes,
    ):
        tab.start_platformio_build()

    assert pump(
        app,
        lambda: (
            tab._build_group_identity is not None
            and "READY" in tab._build_log
        ),
    )

    identity = tab._build_group_identity
    assert identity is not None

    assert pump(
        app,
        lambda: len(group_members(identity) or ()) >= 2,
    )

    return tab, identity


def cleanup(tab, identity, app):
    if identity is not None:
        signal_build_group(identity, force=True)

    tab.stop_platformio_build()
    tab.close()
    app.processEvents()


def test_children_are_cleaned_up_after_cancel():
    app = QApplication.instance() or QApplication([])
    tab = None
    identity = None

    try:
        tab, identity = start_build(app)
        tab.cancel_platformio_build()

        assert tab.build_process.waitForFinished(5000)
        app.processEvents()

        assert pump(
            app,
            lambda: (
                group_members(identity) == ()
                and not tab._build_cleanup_pending
                and tab.build_button.isEnabled()
            ),
        )

        assert "残存プロセスの終了を確認" in (
            tab.build_status.text()
        )

        print("キャンセル後の子プロセス停止: PASS")

    finally:
        if tab is not None:
            cleanup(tab, identity, app)


def test_app_exit_cleans_remaining_children():
    app = QApplication.instance() or QApplication([])
    tab = None
    identity = None

    try:
        tab, identity = start_build(app)

        tab.stop_platformio_build()
        app.processEvents()

        assert (
            tab.build_process.state()
            == QProcess.ProcessState.NotRunning
        )

        assert group_members(identity) == ()

        print("アプリ終了時の親子停止: PASS")

    finally:
        if tab is not None:
            cleanup(tab, identity, app)


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
