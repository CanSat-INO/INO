import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

import project_store
from hybrid_trial_tab import HybridTrialTab, owned_artifact
from simulation_runs import mark_run
from trial_contract import Artifact, MANIFEST, TrialInput, TrialRun


def test_project_history_and_summary_preview(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(project_store, "base_dir", lambda: tmp_path)
    first = project_store.create_project("First")
    second = project_store.create_project("Second")
    for project in (first, second):
        monkeypatch.setenv(project_store.PROJECT_ENV, project.id)
        folder = project.directory / "hybrid-runs" / project.name
        mark_run(folder, "hybrid")
        trial_folder = folder / "mission"
        trial_folder.mkdir()
        inputs = TrialInput("ino", "crane", "standard", "gazebo", "reference", "power-on", 27)
        run = TrialRun(project.name, project.id, (inputs,)).update("running").update(
            "completed", finished_trials=1, artifacts=(Artifact("summary", "result.json"),))
        (trial_folder / MANIFEST).write_text(run.to_json(), encoding="utf-8")
        (trial_folder / "result.json").write_text(project.name, encoding="utf-8")

    tab = HybridTrialTab()
    assert tab.history.count() == 1
    assert tab.history.currentText() == "Second"
    tab.artifacts.setCurrentIndex(1)
    assert tab.details.toPlainText() == "Second"
    monkeypatch.setenv(project_store.PROJECT_ENV, first.id)
    tab.refresh()
    assert tab.history.count() == 1
    assert tab.history.currentText() == "First"
    tab.seed.setText(str(2**64))
    with pytest.raises(ValueError):
        tab.options()
    tab.close()
    assert app is not None


def test_artifact_preview_rejects_links_outside_run(tmp_path):
    folder = tmp_path / "run"
    folder.mkdir()
    outside = tmp_path / "outside.json"
    outside.touch()
    (folder / "report.json").symlink_to(outside)
    with pytest.raises(ValueError):
        owned_artifact(folder, "report.json")


@pytest.mark.parametrize("during_startup", [False, True])
def test_replay_stop_notifies_the_viewer_only_once(monkeypatch, during_startup):
    from unittest.mock import Mock
    from PySide6.QtCore import QProcess

    app = QApplication.instance() or QApplication([])
    tab = HybridTrialTab()
    viewer = Mock()
    viewer.state.return_value = (QProcess.ProcessState.Starting if during_startup else QProcess.ProcessState.Running)
    monkeypatch.setattr(tab, "viewer", viewer)
    for _ in range(4):
        tab.stop()
    if during_startup:
        viewer.terminate.assert_not_called()
        viewer.state.return_value = QProcess.ProcessState.Running
        tab._stop_replay_if_requested()
        tab.stop()
    viewer.terminate.assert_called_once_with()
    assert tab.viewer_stopping
    assert not tab.stop_button.isEnabled()
    assert app is not None
