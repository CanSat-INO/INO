import json

import pytest

from trial_contract import Artifact, TrialInput, TrialRun, Versions


def input_for(backend, seed=27):
    return TrialInput("ino", "crane", "plane", backend, "sdk", "nominal", seed,
                      {"control_period_ms": 20})


def test_round_trip_batch_and_partial_cancel():
    run = TrialRun("run-id", "a" * 32, (input_for("numerical"), input_for("numerical", 33)))
    assert TrialRun.from_json(run.to_json()) == run
    running = run.update("running", versions=Versions("abc123", "worker hash", "model-v2"))
    partial = running.update("running", finished_trials=1,
                             artifacts=(Artifact("result", "trial-0001/result.json"),))
    cancelled = partial.update("cancelled", reason="operator request")
    assert TrialRun.from_json(cancelled.to_json()) == cancelled
    assert cancelled.project_id == run.project_id
    assert cancelled.artifacts == partial.artifacts
    with pytest.raises(ValueError):
        cancelled.update("running")


def test_completed_and_failed_invariants():
    run = TrialRun("id", None, (input_for("gazebo"),))
    preflight_failed = run.update("failed", reason="unavailable backend")
    assert TrialRun.from_json(preflight_failed.to_json()) == preflight_failed
    running = run.update("running")
    with pytest.raises(ValueError):
        running.update("completed")
    with pytest.raises(ValueError):
        running.update("failed")
    full = running.update("running", finished_trials=1)
    with pytest.raises(ValueError):
        full.update("running", finished_trials=0)
    assert full.update("completed").finished_trials == 1


@pytest.mark.parametrize("path", ["../result.json", "/tmp/report", "D:/report", "a\\b",
                                  "a//b", "./report", "."])
def test_rejects_non_portable_artifact_locations(path):
    with pytest.raises(ValueError):
        Artifact("result", path)


def test_rejects_wrong_schema_invalid_seed_and_settings():
    run = TrialRun("id", None, (input_for("numerical"),))
    doc = json.loads(run.to_json())
    for schema, version in (("cansat.simulation.run", 1), (doc["schema"], 2), (doc["schema"], True)):
        with pytest.raises(ValueError):
            TrialRun.from_json(json.dumps({**doc, "schema": schema, "version": version}))
    with pytest.raises(ValueError):
        input_for("numerical", True)
    with pytest.raises(ValueError):
        TrialRun.from_json(json.dumps({**doc, "artifacts": {}}))
    doc["inputs"][0]["settings"]["bad"] = float("nan")
    with pytest.raises(ValueError):
        TrialRun.from_json(json.dumps(doc))


def test_settings_are_deeply_immutable_and_round_trip():
    original = {"stages": [{"levels": [1, 2]}]}
    trial = TrialInput("ino", "crane", "plane", "numerical", "sdk", "nominal", 27, original)
    original["stages"][0]["levels"].append(3)
    with pytest.raises(TypeError):
        trial.settings["new"] = 1
    with pytest.raises(TypeError):
        trial.settings["stages"][0]["levels"] = ()
    with pytest.raises(TypeError):
        trial.settings["stages"][0]["levels"][0] = 9
    run = TrialRun("id", None, (trial,))
    assert json.loads(run.to_json())["inputs"][0]["settings"] == {"stages": [{"levels": [1, 2]}]}
    assert TrialRun.from_json(run.to_json()) == run


@pytest.mark.parametrize("state", ["failed", "cancelled", "running"])
def test_preparing_cannot_credit_completed_trials(state):
    run = TrialRun("id", None, (input_for("numerical"),))
    with pytest.raises(ValueError, match="preparing"):
        run.update(state, finished_trials=1, reason="interrupted" if state != "running" else None)


def test_registered_artifacts_are_append_only():
    result = Artifact("result", "trial-0001/result.json")
    summary = Artifact("summary", "summary.json")
    run = TrialRun("id", None, (input_for("numerical"),)).update("running", artifacts=(result,))
    unchanged = run.update("running", artifacts=())
    assert unchanged.artifacts == (result,)
    completed = unchanged.update("completed", finished_trials=1, artifacts=(summary, result))
    assert completed.artifacts == (result, summary)
    with pytest.raises(ValueError, match="kind"):
        run.update("running", artifacts=(Artifact("log", result.path),))
