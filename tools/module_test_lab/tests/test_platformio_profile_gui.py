"""PlatformIOコード分類GUIの回帰テスト。"""

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from platformio_project_tab import PlatformIOProjectTab


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def reference_project():
    return (
        Path.home()
        / "INO-module-lab/reference/regulus"
    )


def test_regulus_environment_selection(qapp):
    project = reference_project()

    if not (project / "platformio.ini").is_file():
        pytest.skip("REGULUS参考実装が見つかりません")

    tab = PlatformIOProjectTab()

    try:
        tab.path_edit.setText(str(project))

        assert tab.env_combo.count() == 13
        assert tab.env_combo.currentData() == "firmware"
        assert tab.suite_button.isEnabled()

        assert "ミッション制御" in tab.profile_label.text()
        assert "\n" in tab.profile_label.text()

        tab.trusted.setChecked(True)
        assert tab.trusted.isChecked()

        index = tab.env_combo.findData("imu_test")
        assert index >= 0

        tab.env_combo.setCurrentIndex(index)

        assert "センサー単体" in tab.profile_label.text()
        assert not tab.suite_button.isEnabled()
        assert not tab.trusted.isChecked()

    finally:
        tab.close()


def test_unknown_project_is_not_supported(qapp, tmp_path):
    (tmp_path / "platformio.ini").write_text(
        "[env:firmware]\n"
        "platform = espressif32\n"
        "board = esp32-s3-devkitc-1\n"
        "framework = arduino\n",
        encoding="utf-8",
    )

    tab = PlatformIOProjectTab()

    try:
        tab.path_edit.setText(str(tmp_path))

        assert tab.env_combo.count() == 1
        assert tab.env_combo.currentData() == "firmware"
        assert not tab.suite_button.isEnabled()

    finally:
        tab.close()


def test_invalid_project(qapp, tmp_path):
    tab = PlatformIOProjectTab()

    try:
        tab.path_edit.setText(str(tmp_path))

        assert tab.env_combo.count() == 0
        assert not tab.suite_button.isEnabled()
        assert "platformio.ini" in tab.profile_label.text()

    finally:
        tab.close()


def test_project_change_resets_consent(qapp, tmp_path):
    tab = PlatformIOProjectTab()

    try:
        tab.trusted.setChecked(True)
        assert tab.trusted.isChecked()

        tab.path_edit.setText(str(tmp_path))

        assert not tab.trusted.isChecked()
        assert not tab.suite_button.isEnabled()

    finally:
        tab.close()
