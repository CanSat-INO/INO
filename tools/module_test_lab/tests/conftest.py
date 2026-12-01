"""Local fixtures for imported PlatformIO GUI tests."""

from pathlib import Path
import shutil

import pytest


@pytest.fixture
def platformio_gui_sandbox(tmp_path, monkeypatch):
    """Keep GUI process tests independent of a developer's installation."""
    home = tmp_path / "home"
    sandbox = home / "INO-regulus-platformio-build-sandbox"
    sandbox.mkdir(parents=True)
    ini = Path(__file__).resolve().parents[3] / "reference/regulus/platformio.ini"
    shutil.copyfile(ini, sandbox / "platformio.ini")
    pio = home / "ino_platformio_venv/bin/pio"
    pio.parent.mkdir(parents=True)
    pio.write_text("#!/bin/sh\nexit 97\n", encoding="utf-8")
    pio.chmod(0o700)
    (home / "ino_platformio_core_regulus_validation").mkdir()
    monkeypatch.setenv("HOME", str(home))
