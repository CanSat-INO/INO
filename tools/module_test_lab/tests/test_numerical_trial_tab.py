"""The Lab launches the real numerical CLI and reads its completed artifacts."""

import json
import os
from pathlib import Path
import shutil
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import project_store
from numerical_trial_tab import NumericalTrialTab, read_snapshot, safe_artifact
from simulation_runs import mark_run, run_owner


def wait_for(check, limit=25):
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        if check():
            return
        QTest.qWait(20)
    pytest.fail("Timed out waiting for numerical trial UI")


@pytest.fixture
def lab(tmp_path, monkeypatch):
    python = "/usr/bin/python3" if Path("/usr/bin/python3").exists() else sys.executable
    import subprocess
    if not shutil.which("g++") or subprocess.run(
        [python, "-c", "import matplotlib, numpy, yaml"],
        capture_output=True, check=False,
    ).returncode:
        pytest.skip("Numerical CLI needs g++, Matplotlib, NumPy and PyYAML")
    monkeypatch.setenv("CANSAT_NUMERICAL_PYTHON", python)
    monkeypatch.setattr(project_store, "base_dir", lambda: tmp_path)
    project = project_store.create_project("数値試験班")
    monkeypatch.setenv(project_store.PROJECT_ENV, project.id)
    app = QApplication.instance() or QApplication([])
    tab = NumericalTrialTab()
    tab.show()
    try:
        wait_for(tab.start_button.isEnabled)
        yield tab, project
    finally:
        if tab.active():
            tab.stop()
            wait_for(lambda: not tab.active())
        tab.close()
        app.processEvents()


def click(button):
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def test_real_run_renders_results_and_isolates_project(lab, monkeypatch):
    tab, project = lab
    assert tab.scenario.count() == 12
    tab.controller.setCurrentIndex(tab.controller.findData("reference-mission"))
    click(tab.start_button)
    wait_for(lambda: not tab.active())
    folder = tab.history.currentData()
    result = read_snapshot(folder)
    assert result.state == "completed"
    assert result.project_id == run_owner(folder) == project.id
    assert tab.progress.value() == 1
    assert tab.metrics.rowCount() >= 3
    png = tab.artifacts.findText("timeseries.png")
    assert png >= 0
    tab.artifacts.setCurrentIndex(png)
    assert not tab.file_image.pixmap().isNull()
    csv = tab.artifacts.findText("sensors.csv")
    assert csv >= 0
    tab.artifacts.setCurrentIndex(csv)
    assert tab.file_text.toPlainText()
    another = project_store.create_project("別の班")
    monkeypatch.setenv(project_store.PROJECT_ENV, another.id)
    tab.refresh_history()
    assert tab.history.count() == 0


def test_cancel_retains_completed_trial_and_owner(lab, monkeypatch):
    tab, project = lab
    tab.mode.setCurrentIndex(tab.mode.findData(True))
    tab.seeds.setText(", ".join(str(seed) for seed in range(10)))
    tab.plot.setChecked(False)
    click(tab.start_button)
    folder = tab._folder
    wait_for(lambda: tab.progress.value() >= 1)
    another = project_store.create_project("切替後")
    monkeypatch.setenv(project_store.PROJECT_ENV, another.id)
    click(tab.stop_button)
    wait_for(lambda: not tab.active())
    run = read_snapshot(folder)
    assert run.state == "cancelled"
    assert 1 <= run.finished_trials < len(run.inputs)
    assert run.project_id == run_owner(folder) == project.id
    assert tab.history.count() == 0
    monkeypatch.setenv(project_store.PROJECT_ENV, project.id)
    tab.refresh_history()
    assert tab.history.currentData() == folder
    assert tab.artifacts.findText("summary.json") >= 0


def test_invalid_custom_input_and_controller_build_failure(lab, tmp_path):
    tab, project = lab
    tab.controller.setCurrentIndex(tab.controller.findData("custom"))
    header = tmp_path / "bad format.hpp"
    header.write_text("intentionally invalid C++\n", encoding="utf-8")
    tab.custom_controller.setText(str(header))
    click(tab.start_button)
    assert not tab.active()
    assert "信頼" in tab.status.text()
    tab.trust.setChecked(True)
    click(tab.start_button)
    wait_for(lambda: not tab.active())
    folder = tab.history.currentData()
    snapshot = read_snapshot(folder)
    assert snapshot.state == "failed"
    assert snapshot.finished_trials == 0
    assert snapshot.project_id == project.id
    assert "失敗" in tab.status.text()
    assert any("build" in tab.artifacts.itemText(i) for i in range(tab.artifacts.count()))


def test_mark_run_preserves_explicit_project_and_rejects_unsafe_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv(project_store.PROJECT_ENV, "a" * 32)
    mark_run(tmp_path / "legacy-call", "old")
    mark_run(tmp_path / "fixed", "numerical", project_id=None)
    assert run_owner(tmp_path / "legacy-call") == "a" * 32
    manifest = tmp_path / "fixed" / "lab-project.json"
    assert json.loads(manifest.read_text(encoding="utf-8"))["project_id"] is None
    artifact = tmp_path / "outside.json"
    artifact.write_text("{}", encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    (root / "link.json").symlink_to(artifact)
    assert safe_artifact(root, "link.json") is None
    assert safe_artifact(root, "../outside.json") is None
