"""GUI cancellation tests for PlatformIO."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    yield application


@pytest.fixture
def tab(app):
    widget = gui.PlatformIOProjectTab()

    project = (
        Path.home()
        / "INO-regulus-platformio-build-sandbox"
    )

    assert (project / "platformio.ini").is_file()

    widget.path_edit.setText(str(project))
    widget.refresh_profiles()

    index = widget.env_combo.findData("i2c_scan")
    assert index >= 0
    widget.env_combo.setCurrentIndex(index)

    try:
        yield widget
    finally:
        widget.stop_platformio_build()
        widget.close()
        app.processEvents()


def simulated_plan(script):
    return {
        "project": str(
            Path.home()
            / "INO-regulus-platformio-build-sandbox"
        ),
        "environment": "i2c_scan",
        "program": sys.executable,
        "arguments": ["-u", "-c", script],
        "core_dir": str(Path.home()),
        "upload": False,
    }


def test_cancel_button_initially_disabled(tab):
    assert not tab.cancel_build_button.isEnabled()
    assert not tab._build_cancel_requested


def test_confirmation_no_prevents_build(tab):
    with patch.object(
        gui, "prepare_build",
        return_value=simulated_plan("print('unused')"),
    ), patch.object(
        QMessageBox, "question",
        return_value=QMessageBox.StandardButton.No,
    ):
        tab.start_platformio_build()

    assert (
        tab.build_process.state()
        == QProcess.ProcessState.NotRunning
    )
    assert not tab.cancel_build_button.isEnabled()


def test_running_build_can_be_cancelled(tab, app):
    script = (
        "import time; "
        "print('running', flush=True); "
        "time.sleep(15)"
    )

    with patch.object(
        gui, "prepare_build",
        return_value=simulated_plan(script),
    ), patch.object(
        QMessageBox, "question",
        return_value=QMessageBox.StandardButton.Yes,
    ):
        tab.start_platformio_build()

        assert tab.build_process.waitForStarted(5000)

        # QProcessの起動だけでなく、
        # 専用プロセスグループの識別完了を待つ。
        deadline = time.monotonic() + 3.0

        while (
            tab._build_group_identity is None
            and time.monotonic() < deadline
        ):
            app.processEvents()
            time.sleep(0.01)

        assert tab._build_group_identity is not None, (
            "専用プロセスグループを識別できません"
        )
        assert not tab._build_capture_failed
        assert tab._build_group_identity.pgid == int(
            tab.build_process.processId()
        )

        assert tab.cancel_build_button.isEnabled()
        assert not tab.build_button.isEnabled()

        tab.cancel_platformio_build()

        assert tab._build_cancel_requested
        assert not tab.cancel_build_button.isEnabled()

        assert tab.build_process.waitForFinished(5000)
        app.processEvents()

        assert "ビルド: キャンセル" in (
            tab.build_status.text()
        )
        assert "FAILED" not in tab.build_status.text()

        assert not tab._build_cancel_requested
        assert not tab.cancel_build_button.isEnabled()
        assert tab.build_button.isEnabled()


def test_failed_build_remains_failed(tab, app):
    script = (
        "import sys; "
        "print('test.cpp:4: error: simulated', flush=True); "
        "print('[FAILED]', flush=True); "
        "sys.exit(2)"
    )

    with patch.object(
        gui, "prepare_build",
        return_value=simulated_plan(script),
    ), patch.object(
        QMessageBox, "question",
        return_value=QMessageBox.StandardButton.Yes,
    ):
        tab.start_platformio_build()

        assert tab.build_process.waitForStarted(5000)
        assert tab.build_process.waitForFinished(5000)

        app.processEvents()

        assert "ビルド: FAILED" in (
            tab.build_status.text()
        )
        assert "終了コード: 2" in (
            tab.build_status.text()
        )
        assert "エラー: 1件" in (
            tab.build_status.text()
        )
        assert not tab.cancel_build_button.isEnabled()


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
