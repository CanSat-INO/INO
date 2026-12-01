"""Safety and output tests for PlatformIO build preparation."""

import pytest

from platformio_build_runner import (
    prepare_build,
    summarize_build_output,
)


@pytest.fixture
def layout(tmp_path):
    home = tmp_path

    project = home / "INO-regulus-platformio-build-sandbox"
    project.mkdir()

    (project / "platformio.ini").write_text(
        "[env]\n"
        "platform = espressif32\n"
        "board = esp32-s3-devkitc-1\n"
        "framework = arduino\n"
        "\n"
        "[env:i2c_scan]\n"
        "build_src_filter = +<bringup/i2c_scan.cpp>\n",
        encoding="utf-8",
    )

    pio = home / "ino_platformio_venv/bin/pio"
    pio.parent.mkdir(parents=True)
    pio.write_text("#!/bin/sh\nexit 0\n")
    pio.chmod(0o755)

    core = home / "ino_platformio_core_regulus_validation"
    core.mkdir()

    return home, project


def test_valid_build_plan(layout):
    home, project = layout
    plan = prepare_build(project, "i2c_scan", home)

    assert plan["environment"] == "i2c_scan"
    assert plan["arguments"][0] == "run"
    assert plan["arguments"][-1] == "i2c_scan"
    assert plan["upload"] is False
    assert "upload" not in plan["arguments"]
    assert "-t" not in plan["arguments"]


def test_unknown_environment_rejected(layout):
    home, project = layout

    with pytest.raises(ValueError):
        prepare_build(project, "unknown", home)


def test_invalid_environment_name_rejected(layout):
    home, project = layout

    with pytest.raises(ValueError):
        prepare_build(project, "../upload", home)


def test_external_project_rejected(layout, tmp_path):
    home, _ = layout

    external = tmp_path / "external"
    external.mkdir()

    with pytest.raises(ValueError):
        prepare_build(external, "i2c_scan", home)


def test_symlinked_ini_rejected(layout):
    home, project = layout
    ini = project / "platformio.ini"
    original = project / "original.ini"

    ini.rename(original)
    ini.symlink_to(original)

    with pytest.raises(ValueError):
        prepare_build(project, "i2c_scan", home)


def test_symlinked_build_directory_rejected(layout):
    home, project = layout

    (project / ".pio").symlink_to(
        home / "ino_platformio_core_regulus_validation",
        target_is_directory=True,
    )

    with pytest.raises(ValueError):
        prepare_build(project, "i2c_scan", home)


def test_success_log():
    log = """
RAM:   [=         ]   7.4% (used 24192 bytes from 327680 bytes)
Flash: [          ]   4.9% (used 321388 bytes from 6553600 bytes)
================ [SUCCESS] Took 10.0 seconds ================
"""

    result = summarize_build_output(log, 0)

    assert result["status"] == "SUCCESS"
    assert result["ram_percent"] == 7.4
    assert result["flash_percent"] == 4.9
    assert result["warning_count"] == 0


def test_warning_and_failure():
    log = """
main.cpp:10: warning: example warning
main.cpp:20: error: example error
================ [FAILED] Took 2.0 seconds ================
"""

    result = summarize_build_output(log, 1)

    assert result["status"] == "FAILED"
    assert result["warning_count"] == 1
    assert result["error_count"] == 1


def test_exit_code_overrides_success_text():
    result = summarize_build_output("[SUCCESS]", 1)
    assert result["status"] == "FAILED"


def test_missing_result_is_not_success():
    result = summarize_build_output("Compiling...", 0)
    assert result["status"] == "INCOMPLETE"
