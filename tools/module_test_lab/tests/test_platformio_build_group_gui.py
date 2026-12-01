"""Test GUI capture and residual-build protection."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui
from platformio_build_group import (
    group_members,
    signal_build_group,
)


def pump_until(app, predicate, seconds=4):
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        app.processEvents()

        if predicate():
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


def start_simulation(tab, sandbox, script):
    plan = {
        "project": str(sandbox),
        "environment": "i2c_scan",
        "program": sys.executable,
        "arguments": ["-B", "-u", "-c", script],
        "core_dir": str(Path.home()),
        "upload": False,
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


def test_gui_captures_build_group():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()

    try:
        script = (
            "import time; "
            "print('READY', flush=True); "
            "time.sleep(10)"
        )

        start_simulation(tab, sandbox, script)

        assert pump_until(
            app,
            lambda: tab._build_group_identity is not None,
        )

        identity = tab._build_group_identity

        assert identity.pgid > 1
        assert identity.pgid in group_members(identity)

        print("GUIのグループ識別情報取得: PASS")

        tab.cancel_platformio_build()

        assert tab.build_process.waitForFinished(5000)
        app.processEvents()

        assert group_members(identity) == ()
        assert tab.build_button.isEnabled()

        print("通常停止後の再ビルド許可: PASS")

    finally:
        cleanup(tab, app)


def test_remaining_child_blocks_next_build():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()

    script = """
import subprocess
import sys
import time

child_code = (
    "import signal,time;"
    "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
    "print('CHILD_READY',flush=True);"
    "time.sleep(10)"
)

child = subprocess.Popen(
    [sys.executable, "-B", "-u", "-c", child_code],
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    stdin=subprocess.DEVNULL,
    text=True,
)

assert child.stdout.readline().strip() == "CHILD_READY"
print("READY", flush=True)
time.sleep(10)
"""

    try:
        start_simulation(tab, sandbox, script)

        assert pump_until(
            app,
            lambda: (
                tab._build_group_identity is not None
                and "READY" in tab._build_log
                and len(
                    group_members(tab._build_group_identity)
                    or ()
                ) >= 2
            ),
        )

        identity = tab._build_group_identity

        print("親子プロセスの識別: PASS")

        tab.cancel_platformio_build()

        assert tab.build_process.waitForFinished(5000)
        app.processEvents()

        remaining = group_members(identity)

        assert remaining is not None
        assert len(remaining) >= 1
        assert not tab.build_button.isEnabled()

        assert "残存プロセス" in (
            tab.build_status.text()
        )

        print("残存プロセス検出: PASS")
        print("再ビルド禁止: PASS")

    finally:
        cleanup(tab, app)


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
