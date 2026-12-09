"""The dashboard test dialog runs the selected owner's script and reports its exit status."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import module_test_dialog as module


def test_run_then_retry_another_role(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "test-module.sh").write_text('echo "tested $1"\n[[ "$1" == camera ]]\n')
    monkeypatch.setattr(module, "ROOT", tmp_path)
    dialog = module.ModuleTestDialog()
    for role, expected in (("Main", "失敗"), ("Camera", "合格")):
        dialog.role.setCurrentText(role)
        dialog.start.click()
        assert not dialog.start.isEnabled()
        for _ in range(200):
            QTest.qWait(10)
            if dialog.start.isEnabled():
                break
        assert expected in dialog.status.text()
        assert "tested " + role.lower() in dialog.log.toPlainText()
    dialog.close()
    app.processEvents()
