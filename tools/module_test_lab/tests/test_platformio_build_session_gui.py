"""Verify the GUI starts builds in an isolated Linux session."""

import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

import platformio_project_tab as gui


def test_gui_build_starts_in_separate_session():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    tab = gui.PlatformIOProjectTab()

    sandbox = (
        Path.home()
        / "INO-regulus-platformio-build-sandbox"
    )

    assert (sandbox / "platformio.ini").is_file()

    script = (
        "import time; "
        "print('simulation running', flush=True); "
        "time.sleep(10)"
    )

    plan = {
        "project": str(sandbox),
        "environment": "i2c_scan",
        "program": sys.executable,
        "arguments": ["-B", "-u", "-c", script],
        "core_dir": str(Path.home()),
        "upload": False,
    }

    try:
        tab.path_edit.setText(str(sandbox))
        tab.refresh_profiles()

        index = tab.env_combo.findData("i2c_scan")
        assert index >= 0
        tab.env_combo.setCurrentIndex(index)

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

        assert tab.build_process.waitForStarted(5000)

        pid = int(tab.build_process.processId())
        assert pid > 1

        # QProcess.started は setsid 完了より早い場合がある。
        # 専用セッションの成立を短時間確認する。
        isolated = False

        for _ in range(200):
            try:
                if (
                    os.getpgid(pid) == pid
                    and os.getsid(pid) == pid
                    and pid != os.getpgrp()
                ):
                    isolated = True
                    break
            except ProcessLookupError:
                pass

            app.processEvents()
            time.sleep(0.01)

        assert isolated, "独立セッションを確認できません"

        print("GUIから独立起動: PASS", flush=True)
        print("ビルドPID:", pid, flush=True)
        print("ビルドPGID:", os.getpgid(pid), flush=True)

        assert (
            tab.build_process.state()
            == QProcess.ProcessState.Running
        )

        # 今回は模擬プロセス単体を停止する。
        # 子プロセスの一括停止は次の工程。
        tab.cancel_platformio_build()

        assert tab.build_process.waitForFinished(5000)
        app.processEvents()

        assert "キャンセル" in tab.build_status.text()

        print("模擬ビルドのキャンセル: PASS", flush=True)

    finally:
        tab.stop_platformio_build()
        tab.close()
        app.processEvents()


pytestmark = pytest.mark.usefixtures("platformio_gui_sandbox")
