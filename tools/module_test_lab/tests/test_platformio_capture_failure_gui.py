"""GUI tests for missing build-group identity."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui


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


def test_missing_identity_after_fast_exit_blocks_build():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()

    try:
        script = (
            "import time; "
            "print('short build', flush=True); "
            "time.sleep(0.2)"
        )

        with patch.object(
            gui, "capture_build_group",
            return_value=None,
        ):
            start_simulation(tab, sandbox, script)
            assert tab.build_process.waitForStarted(5000)
            assert tab.build_process.waitForFinished(5000)
            app.processEvents()

        assert tab._build_group_identity is None
        assert tab._build_capture_failed
        assert not tab.build_button.isEnabled()
        assert "再ビルド禁止" in tab.build_status.text()

        with patch.object(
            gui, "prepare_build",
            side_effect=AssertionError(
                "Build must not restart"
            ),
        ):
            tab.start_platformio_build()

        assert not tab.build_button.isEnabled()

        print("早期終了時の再ビルド禁止: PASS")

    finally:
        tab.stop_platformio_build()
        tab.close()
        app.processEvents()


def test_capture_timeout_blocks_new_build():
    app = QApplication.instance() or QApplication([])
    tab, sandbox = create_tab()

    try:
        script = (
            "import time; "
            "print('running', flush=True); "
            "time.sleep(6)"
        )

        with patch.object(
            gui, "capture_build_group",
            return_value=None,
        ):
            start_simulation(tab, sandbox, script)

            assert tab.build_process.waitForStarted(5000)

            deadline = time.monotonic() + 4

            while (
                time.monotonic() < deadline
                and not tab._build_capture_failed
            ):
                app.processEvents()
                time.sleep(0.01)

            assert tab._build_capture_failed
            assert not tab.build_button.isEnabled()

            print("識別タイムアウト時の禁止: PASS")

            tab.cancel_platformio_build()

            assert tab.build_process.waitForFinished(5000)
            app.processEvents()

        assert tab._build_capture_failed
        assert not tab.build_button.isEnabled()

        print("停止後も安全制限を維持: PASS")

    finally:
        tab.stop_platformio_build()
        tab.close()
        app.processEvents()


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
