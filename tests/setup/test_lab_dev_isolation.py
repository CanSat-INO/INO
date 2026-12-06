"""Regression tests for isolated CanSat-lab development data."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "tools/module_test_lab"

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="WSL/Linux HOME and XDG isolation tests",
)


def isolated_env(home):
    home.mkdir(parents=True, exist_ok=True)

    for directory in (
        ".config",
        ".local/share",
        ".cache",
        "runtime",
        "tmp",
    ):
        folder = home / directory
        folder.mkdir(parents=True, exist_ok=True)
        folder.chmod(0o700)

    return {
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
        "GH_PROMPT_DISABLED": "1",
        "GIT_TERMINAL_PROMPT": "0",
    }


def run_isolated(home, code, *args, project_id=None):
    env = isolated_env(home)

    if project_id is not None:
        env["CANSAT_LAB_PROJECT_ID"] = project_id

    result = subprocess.run(
        [sys.executable, "-B", "-c", code, *map(str, args)],
        cwd=LAB,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, (
        result.stdout + "\n" + result.stderr
    )

    return result.stdout.strip()


def snapshot(root):
    return {
        str(path.relative_to(root)):
            hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


CREATE_PROJECT = """
import json
import sys
from pathlib import Path
import project_store as store
import project_settings as settings

home = Path(sys.argv[1])
name = sys.argv[2]

assert Path.home() == home
assert store.base_dir() == home / "cansat_module_lab_data"
assert store.active_id() is None

projects, invalid = store.list_projects()
assert projects == []
assert invalid == 0

project = store.create_project(
    name=name,
    owner="SYNTHETIC_USER",
    purpose="CI isolation test",
)

assert project.directory.is_relative_to(home)

config = settings.read(project.id)
assert config["enabled"] is False
assert config["repository"] == ""
assert config["public_write_consent"] is None

print(json.dumps({
    "id": project.id,
    "directory": str(project.directory),
}))
"""


WRITE_RECORD = """
import sys
from pathlib import Path

import project_store as store

home = Path(sys.argv[1])
marker = sys.argv[2]

project = store.read_project(store.active_id())

assert project.directory.is_relative_to(home)
assert store.data_dir() == project.directory

import records

assert records.DATA_DIR == project.directory
assert records.RECORDS_FILE == project.directory / "records.json"
assert records.load_records() == []

record = records.new_record(
    tester="SYNTHETIC_USER",
    scenario=marker,
)

records.save_records([record])

saved = records.load_records()

assert len(saved) == 1
assert saved[0]["scenario"] == marker
assert saved[0]["project_id"] == project.id
"""


def create_project(home, name):
    return json.loads(
        run_isolated(
            home, CREATE_PROJECT, home, name
        )
    )


def test_project_and_record_isolation(tmp_path):
    production = tmp_path / "production"
    development = tmp_path / "development"

    prod = create_project(production, "PROD_CI")

    run_isolated(
        production,
        WRITE_RECORD,
        production,
        "PRODUCTION_RECORD",
        project_id=prod["id"],
    )

    before = snapshot(production)
    assert before

    dev = create_project(development, "DEV_CI")

    assert prod["id"] != dev["id"]

    run_isolated(
        development,
        WRITE_RECORD,
        development,
        "DEVELOPMENT_RECORD",
        project_id=dev["id"],
    )

    run_isolated(
        development,
        """
import sys
import project_store as store

projects, invalid = store.list_projects()

assert invalid == 0
assert len(projects) == 1
assert projects[0].id == sys.argv[1]

try:
    store.read_project(sys.argv[2])
except ValueError:
    pass
else:
    raise AssertionError("Foreign project was accessible")
""",
        dev["id"],
        prod["id"],
    )

    assert snapshot(production) == before


WRITE_SQLITE = """
import sqlite3
import sys
from pathlib import Path
from telemetry_session_journal import TelemetrySessionJournal

home = Path(sys.argv[1])
directory = home / ".local/share/cansat-lab/telemetry-sessions"

journal = TelemetrySessionJournal(directory)

assert journal.path.resolve().is_relative_to(home.resolve())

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
"""


WRITE_SETTINGS = """
import sys
from pathlib import Path
from PySide6.QtCore import QSettings

home = Path(sys.argv[1])
marker = sys.argv[2]

settings = QSettings("CanSat-INO", "Lab")

assert Path(settings.fileName()).is_relative_to(home)
assert settings.value("ci/isolation_marker") is None

settings.setValue("ci/isolation_marker", marker)
settings.sync()

assert settings.status() == QSettings.Status.NoError
assert settings.value("ci/isolation_marker") == marker
"""


def test_sqlite_and_qt_settings_isolation(tmp_path):
    production = tmp_path / "production"
    development = tmp_path / "development"

    run_isolated(
        production, WRITE_SQLITE, production
    )

    run_isolated(
        production,
        WRITE_SETTINGS,
        production,
        "PRODUCTION",
    )

    before = snapshot(production)
    assert before

    run_isolated(
        development, WRITE_SQLITE, development
    )

    run_isolated(
        development,
        WRITE_SETTINGS,
        development,
        "DEVELOPMENT",
    )

    assert snapshot(production) == before
    assert snapshot(development)
