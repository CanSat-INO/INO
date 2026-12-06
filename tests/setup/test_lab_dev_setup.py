"""Regression tests for the WSL development setup workflow.

The actual setup script is exercised with temporary repositories.
Python installation and namespace preflight are mocked.
No packages are downloaded and no remote repository is contacted.
"""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "scripts/setup_lab_dev_wsl.sh"

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="WSL/Linux setup workflow",
)


def executable(path, content):
    path.write_text(content, encoding="utf-8")
    path.chmod(0o700)


def digest(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


@pytest.fixture
def sandbox(tmp_path):
    home = tmp_path.resolve() / "home"
    home.mkdir()

    repo = home / "INO-cansat-lab-test"
    repo.mkdir()

    scripts = repo / "scripts"
    scripts.mkdir()

    fake_bin = home / "fake-bin"
    fake_bin.mkdir()

    log = home / "commands.log"

    env = {
        "HOME": str(home),
        "PATH": str(fake_bin) + ":/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "TEST_COMMAND_LOG": str(log),
        "FAKE_PYTHON": str(fake_bin / "venv-python"),
    }

    subprocess.run(
        [
            "git", "init", "-q",
            "-b", "feature/setup-test",
            str(repo),
        ],
        env=env,
        check=True,
    )

    subprocess.run(
        [
            "git", "-C", str(repo),
            "remote", "add", "origin",
            "https://example.invalid/test/repo.git",
        ],
        env=env,
        check=True,
    )

    shutil.copy2(
        SETUP,
        scripts / "setup_lab_dev_wsl.sh",
    )

    executable(
        scripts / "launch_lab_dev_wsl.sh",
        """#!/bin/bash
set -eu
test "$#" = "1"
test "$1" = "--diagnose"
echo "MOCK: launcher diagnostics"
""",
    )

    executable(
        fake_bin / "unshare",
        """#!/bin/bash
set -eu
echo "unshare $*" >> "$TEST_COMMAND_LOG"
test "${MOCK_UNSHARE_FAIL:-0}" = "0"
""",
    )

    executable(
        fake_bin / "python3",
        """#!/bin/bash
set -eu
echo "python3 $*" >> "$TEST_COMMAND_LOG"
test "$1" = "-m"
test "$2" = "venv"
mkdir -p "$3/bin"
cp "$FAKE_PYTHON" "$3/bin/python"
chmod 700 "$3/bin/python"
""",
    )

    executable(
        fake_bin / "venv-python",
        """#!/bin/bash
set -eu
echo "venv-python $*" >> "$TEST_COMMAND_LOG"

if [[ "$*" == "-m pip check" ]]; then
    exit 0
elif [[ "$*" == "-m pip install -r requirements-gui.txt -r requirements-dev.txt" ]]; then
    exit 0
elif [[ "$*" == "-B -c import PySide6, numpy, yaml, pytest" ]]; then
    exit 0
fi

echo "Unexpected Python command" >&2
exit 1
""",
    )

    return {
        "home": home,
        "repo": repo,
        "env": env,
        "log": log,
        "data": home / "cansat-lab-test-home",
        "launcher": home / ".local/bin/cansat-lab-test",
    }


def run_setup(sandbox, **overrides):
    env = dict(sandbox["env"])
    env.update(overrides)

    return subprocess.run(
        [
            "bash",
            str(
                sandbox["repo"]
                / "scripts/setup_lab_dev_wsl.sh"
            ),
        ],
        cwd=sandbox["repo"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def git_value(sandbox, *args):
    return subprocess.check_output(
        ["git", *args],
        cwd=sandbox["repo"],
        env=sandbox["env"],
        text=True,
    ).strip()


def require_success(result):
    assert result.returncode == 0, (
        result.stdout + "\n" + result.stderr
    )
    assert "DEVELOPMENT SETUP PASS" in result.stdout


def test_fresh_setup(sandbox):
    assert not sandbox["launcher"].exists()
    assert not sandbox["data"].exists()

    require_success(run_setup(sandbox))

    assert sandbox["launcher"].is_file()
    assert (sandbox["repo"] / ".venv/bin/python").is_file()

    for directory in (
        ".config",
        ".local/share",
        ".cache",
        "tmp",
        "runtime",
    ):
        assert (sandbox["data"] / directory).is_dir()

    assert git_value(
        sandbox,
        "config", "--local", "push.default",
    ) == "nothing"

    assert git_value(
        sandbox,
        "remote", "get-url", "--push", "origin",
    ) == str(
        sandbox["data"] / ".git-push-disabled"
    )

    assert git_value(
        sandbox,
        "remote", "get-url", "origin",
    ) == "https://example.invalid/test/repo.git"


def test_repeated_setup_preserves_data(sandbox):
    require_success(run_setup(sandbox))

    marker = sandbox["data"] / "record.txt"
    marker.write_text(
        "SYNTHETIC_RECORD", encoding="utf-8"
    )

    before = digest(marker)
    launcher_before = digest(sandbox["launcher"])

    python = sandbox["repo"] / ".venv/bin/python"
    python_before = digest(python)

    log_before = sandbox["log"].read_text(
        encoding="utf-8"
    )

    require_success(run_setup(sandbox))

    assert digest(marker) == before
    assert digest(sandbox["launcher"]) == launcher_before
    assert digest(python) == python_before

    log_after = sandbox["log"].read_text(
        encoding="utf-8"
    )

    assert log_after.count("python3 -m venv") == 1
    assert log_after.count("venv-python -m pip install") == 1

    assert log_after.startswith(log_before)


def test_reject_main_branch(sandbox):
    subprocess.run(
        ["git", "symbolic-ref", "HEAD", "refs/heads/main"],
        cwd=sandbox["repo"],
        env=sandbox["env"],
        check=True,
    )

    result = run_setup(sandbox)

    assert result.returncode != 0
    assert "STOP" in result.stdout

    assert not sandbox["data"].exists()
    assert not sandbox["launcher"].exists()


def test_preserve_different_launcher(sandbox):
    require_success(run_setup(sandbox))

    sandbox["launcher"].write_text(
        "#!/bin/bash\n# Existing launcher\n",
        encoding="utf-8",
    )

    before = digest(sandbox["launcher"])

    result = run_setup(sandbox)

    assert result.returncode != 0
    assert "STOP" in result.stdout
    assert digest(sandbox["launcher"]) == before


def test_namespace_failure_stops_setup(sandbox):
    result = run_setup(
        sandbox,
        MOCK_UNSHARE_FAIL="1",
    )

    assert result.returncode != 0
    assert not sandbox["data"].exists()
    assert not sandbox["launcher"].exists()
    assert not (sandbox["repo"] / ".venv").exists()


def test_reject_symlink_data_home(sandbox):
    external = sandbox["home"] / "synthetic-production"
    external.mkdir()

    marker = external / "record.txt"
    marker.write_text(
        "PROTECTED_RECORD", encoding="utf-8"
    )

    before = digest(marker)

    sandbox["data"].symlink_to(
        external, target_is_directory=True
    )

    result = run_setup(sandbox)

    assert result.returncode != 0
    assert digest(marker) == before
    assert list(external.iterdir()) == [marker]
    assert not sandbox["launcher"].exists()


def test_reject_symlink_venv(sandbox):
    external = sandbox["home"] / "synthetic-production-venv"
    external.mkdir()

    marker = external / "marker.txt"
    marker.write_text(
        "PROTECTED_VENV", encoding="utf-8"
    )

    before = digest(marker)

    (sandbox["repo"] / ".venv").symlink_to(
        external, target_is_directory=True
    )

    result = run_setup(sandbox)

    assert result.returncode != 0
    assert digest(marker) == before
    assert list(external.iterdir()) == [marker]
    assert not sandbox["launcher"].exists()


def test_reject_symlink_launcher(sandbox):
    external = sandbox["home"] / "protected-launcher.sh"

    executable(
        external,
        "#!/bin/bash\n# Protected launcher\n",
    )

    before = digest(external)

    sandbox["launcher"].parent.mkdir(
        parents=True
    )

    sandbox["launcher"].symlink_to(external)

    result = run_setup(sandbox)

    assert result.returncode != 0
    assert sandbox["launcher"].is_symlink()
    assert digest(external) == before


def test_preserve_existing_push_url(sandbox):
    existing = str(
        sandbox["home"] / "existing-remote"
    )

    git_value(
        sandbox,
        "config", "--local",
        "remote.origin.pushurl", existing,
    )

    result = run_setup(sandbox)

    assert result.returncode != 0

    assert git_value(
        sandbox,
        "config", "--local",
        "remote.origin.pushurl",
    ) == existing

    assert not sandbox["launcher"].exists()


def test_reject_occupied_blocked_push_path(sandbox):
    sandbox["data"].mkdir()

    blocked = (
        sandbox["data"] / ".git-push-disabled"
    )

    blocked.mkdir()

    marker = blocked / "protected.txt"
    marker.write_text(
        "PROTECTED_PATH", encoding="utf-8"
    )

    before = digest(marker)

    result = run_setup(sandbox)

    assert result.returncode != 0
    assert digest(marker) == before
    assert not sandbox["launcher"].exists()


def test_explicit_origin_push_is_blocked(sandbox):
    require_success(run_setup(sandbox))

    env = dict(sandbox["env"])

    # Only local Git transport is permitted in this test.
    env["GIT_ALLOW_PROTOCOL"] = "file"

    subprocess.run(
        [
            "git",
            "-c", "user.name=CI Test",
            "-c", "user.email=ci@example.invalid",
            "-c", "commit.gpgsign=false",
            "commit", "--allow-empty",
            "-m", "Synthetic test commit",
        ],
        cwd=sandbox["repo"],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    blocked = (
        sandbox["data"] / ".git-push-disabled"
    )

    assert not blocked.exists()

    result = subprocess.run(
        [
            "git", "push",
            "--no-follow-tags",
            "--recurse-submodules=no",
            "origin",
            "HEAD:refs/heads/feature/setup-test",
        ],
        cwd=sandbox["repo"],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )

    assert result.returncode != 0
    assert not blocked.exists()

    assert git_value(
        sandbox,
        "config", "--local", "push.default",
    ) == "nothing"

    assert git_value(
        sandbox,
        "remote", "get-url", "--push", "origin",
    ) == str(blocked)
