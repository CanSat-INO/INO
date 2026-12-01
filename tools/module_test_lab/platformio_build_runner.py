"""PlatformIO build validation and log analysis.

This module does not execute PlatformIO.
It creates a validated build plan for future GUI integration.
"""

import argparse
import configparser
import json
import os
import re
from pathlib import Path


ENV_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def prepare_build(project, environment, home=None):
    """Validate a sandbox project and prepare a build-only command."""

    home = Path(home) if home is not None else Path.home()
    # ビルド可能なのは、明示的に指定した
    # 検証済みプロジェクトのみ。
    allowed_projects = (
        home / "INO-regulus-platformio-build-sandbox",
        home / "INO-regulus-wcpp-demo-sandbox",
    )

    project = Path(project).expanduser()

    if any(p.is_symlink() for p in allowed_projects):
        raise ValueError("検証用コピーがシンボリックリンクです")

    if not project.is_dir() or project.is_symlink():
        raise ValueError("有効な検証用フォルダではありません")

    if not any(
        project.resolve() == allowed.resolve()
        for allowed in allowed_projects
    ):
        raise ValueError("許可されていないプロジェクトです")

    ini = project / "platformio.ini"

    if not ini.is_file() or ini.is_symlink():
        raise ValueError("有効なplatformio.iniがありません")

    for item in (
        project / ".pio",
        project / ".pio/build",
        project / ".pio/libdeps",
        project / ".pio/build" / environment,
    ):
        if item.is_symlink():
            raise ValueError("ビルド保存先にリンクがあります")

    if not ENV_PATTERN.fullmatch(environment):
        raise ValueError("ビルド環境名が不正です")

    config = configparser.ConfigParser(
        interpolation=None,
        strict=False,
    )

    with ini.open(encoding="utf-8") as stream:
        config.read_file(stream)

    if not config.has_section("env:" + environment):
        raise ValueError("指定されたビルド環境がありません")

    pio = home / "ino_platformio_venv/bin/pio"
    core = home / "ino_platformio_core_regulus_validation"

    if pio.is_symlink() or not pio.is_file():
        raise ValueError("専用PlatformIOがありません")

    if not os.access(pio, os.X_OK):
        raise ValueError("PlatformIOを実行できません")

    if core.is_symlink() or not core.is_dir():
        raise ValueError("専用PlatformIO保存先が不正です")

    return {
        "project": str(project.resolve()),
        "environment": environment,
        "program": str(pio.resolve()),
        "arguments": [
            "run",
            "-d",
            str(project.resolve()),
            "-e",
            environment,
        ],
        "core_dir": str(core.resolve()),
        "upload": False,
    }


def summarize_build_output(output, exit_code):
    """Extract build status, warnings, errors and memory usage."""

    warnings = []
    errors = []

    for line in output.splitlines():
        if re.search(r"\bwarning:", line, re.IGNORECASE):
            warnings.append(line.strip())

        if re.search(r"\berror:", line, re.IGNORECASE):
            errors.append(line.strip())

    def memory_percent(name):
        pattern = (
            rf"(?m)^\s*{name}:\s*.*?"
            rf"(\d+(?:\.\d+)?)%"
        )
        match = re.search(pattern, output)
        return float(match.group(1)) if match else None

    if exit_code != 0 or "[FAILED]" in output:
        status = "FAILED"
    elif "[SUCCESS]" in output:
        status = "SUCCESS"
    else:
        status = "INCOMPLETE"

    return {
        "status": status,
        "exit_code": exit_code,
        "warning_count": len(warnings),
        "error_count": len(errors),
        "warnings": warnings[:100],
        "errors": errors[:100],
        "ram_percent": memory_percent("RAM"),
        "flash_percent": memory_percent("Flash"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("environment")
    args = parser.parse_args()

    try:
        result = prepare_build(
            args.project,
            args.environment,
        )
    except (OSError, ValueError, configparser.Error) as exc:
        parser.exit(1, f"検証エラー: {exc}\n")

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
