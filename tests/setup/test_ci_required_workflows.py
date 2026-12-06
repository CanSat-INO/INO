"""Regression checks for required CI workflow configuration."""

from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"

EXPECTED = {
    "build.yml": {
        "firmware": {},
        "host-tests": {"python": ["3.12", "3.14"]},
        "mac-host-smoke": {"python": ["3.12", "3.14"]},
        "web": {},
        "ros": {},
    },
    "can-draft.yml": {
        "can-draft": {},
    },
    "can-offline.yml": {
        "offline": {
            "os": [
                "ubuntu-24.04",
                "windows-latest",
                "macos-latest",
            ]
        },
    },
}


def load_workflow(filename):
    path = WORKFLOWS / filename

    return yaml.load(
        path.read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )


@pytest.mark.parametrize("filename", EXPECTED)
def test_required_workflow_runs_for_all_pull_requests(filename):
    config = load_workflow(filename)

    assert config["on"]["pull_request"] == {}
    assert "workflow_dispatch" in config["on"]
    assert config["permissions"] == {"contents": "read"}


@pytest.mark.parametrize("filename", EXPECTED)
def test_required_jobs_and_matrix_are_preserved(filename):
    config = load_workflow(filename)
    jobs = config["jobs"]

    assert set(jobs) == set(EXPECTED[filename])

    for name, expected_matrix in EXPECTED[filename].items():
        actual = (
            jobs[name]
            .get("strategy", {})
            .get("matrix", {})
        )

        assert actual == expected_matrix


@pytest.mark.parametrize("filename", EXPECTED)
def test_required_jobs_cannot_silently_skip_or_ignore_failure(filename):
    config = load_workflow(filename)

    for name, job in config["jobs"].items():
        assert "if" not in job, name

        assert job.get(
            "continue-on-error", "false"
        ) == "false", name

        for step in job.get("steps", []):
            assert "if" not in step, name
            assert step.get(
                "continue-on-error", "false"
            ) == "false", name
