"""Portable CanSat-lab host and Qt smoke tests."""

import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "tools/module_test_lab"

pytestmark = pytest.mark.skipif(
    sys.platform not in ("linux", "darwin"),
    reason="Linux and macOS host smoke tests",
)


def run_smoke(tmp_path, code):
    home = tmp_path.resolve() / "home"
    home.mkdir()

    for name in (
        ".config",
        ".local/share",
        ".cache",
        "runtime",
        "tmp",
    ):
        directory = home / name
        directory.mkdir(parents=True, exist_ok=True)
        directory.chmod(0o700)

    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "XDG_RUNTIME_DIR": str(home / "runtime"),
        "TMPDIR": str(home / "tmp"),
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GH_PROMPT_DISABLED": "1",
    }

    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(home)],
        cwd=LAB,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, (
        result.stdout + "\n" + result.stderr
    )


def test_portable_project_storage(tmp_path):
    run_smoke(
        tmp_path,
        """
import os
import sqlite3
import sys
from pathlib import Path

import project_store as store
import project_settings as settings

home = Path(sys.argv[1])

assert Path.home() == home
assert store.base_dir().is_relative_to(home)

project = store.create_project(
    name="PORTABLE_CI",
    owner="SYNTHETIC_USER",
    purpose="Cross-platform smoke test",
)

assert project.directory.is_relative_to(home)

loaded = store.read_project(project.id)

assert loaded.id == project.id
assert loaded.name == "PORTABLE_CI"

config = settings.read(project.id)

assert config["enabled"] is False
assert config["public_write_consent"] is None

os.environ[store.PROJECT_ENV] = project.id

import records

assert records.DATA_DIR == project.directory

record = records.new_record(
    tester="SYNTHETIC_USER",
    scenario="Portable CI record",
)

records.save_records([record])

saved = records.load_records()

assert len(saved) == 1
assert saved[0]["id"] == record["id"]

from telemetry_session_journal import TelemetrySessionJournal

journal = TelemetrySessionJournal(
    project.directory / "sessions"
)

assert journal.path.resolve().is_relative_to(home)

journal.append({
    "time_s": 0.0,
    "altitude_m": 10.0,
    "accel_mps2": 9.81,
    "pressure_pa": 101325.0,
    "phase": "CI_TEST",
    "source": "demo",
})

path = journal.path

close = getattr(journal, "close", None)

if callable(close):
    close()

with sqlite3.connect(
    path.as_uri() + "?mode=ro", uri=True
) as db:
    assert db.execute(
        "SELECT COUNT(*) FROM telemetry"
    ).fetchone()[0] == 1

    assert db.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0] == "ok"
""",
    )


def test_portable_qt_and_dependencies(tmp_path):
    run_smoke(
        tmp_path,
        """
import sys
from pathlib import Path

import numpy as np
import yaml
import PySide6

from PySide6 import QtPdf
from PySide6 import QtWebEngineWidgets
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QLabel

home = Path(sys.argv[1])

assert np.mean([1.0, 2.0, 3.0]) == 2.0
assert yaml.safe_load("enabled: true")["enabled"] is True

app = QApplication([])

label = QLabel("CanSat-lab portable CI")
label.resize(320, 120)
label.show()

app.processEvents()

assert label.isVisible()
assert label.text() == "CanSat-lab portable CI"

settings_path = home / ".config" / "portable-ci.ini"

settings = QSettings(
    str(settings_path),
    QSettings.Format.IniFormat,
)

settings.setValue("test/value", "PORTABLE")
settings.sync()

assert settings.status() == QSettings.Status.NoError
assert settings.value("test/value") == "PORTABLE"
assert settings_path.is_file()

label.close()
app.processEvents()
app.quit()
""",
    )
