"""Versioned run envelope shared by CLI and Lab without GUI or simulator imports."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
import json
from pathlib import PurePosixPath, PureWindowsPath
from types import MappingProxyType

SCHEMA = "cansat.trial.run"
VERSION = 1
MANIFEST = "trial-run.json"

TRANSITIONS = {
    "preparing": {"running", "cancelled", "failed"},
    "running": {"completed", "cancelled", "failed"},
    "completed": set(),
    "cancelled": set(),
    "failed": set(),
}


def require_text(value, label):
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError(f"{label}: expected non-empty text")


def freeze_json(value):
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise ValueError("settings: expected string keys")
        return MappingProxyType({key: freeze_json(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze_json(item) for item in value)
    if value is None or type(value) in (str, bool, int, float):
        json.dumps(value, allow_nan=False)
        return value
    raise ValueError("settings: expected JSON values")


def thaw_json(value):
    if isinstance(value, Mapping):
        return {key: thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw_json(item) for item in value]
    return value


@dataclass(frozen=True)
class TrialInput:
    vehicle_profile: str
    release: str
    field: str
    backend: str
    controller: str
    scenario: str
    seed: int
    settings: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for key in ("vehicle_profile", "release", "field", "backend", "controller", "scenario"):
            require_text(getattr(self, key), key)
        if type(self.seed) is not int or not 0 <= self.seed < 2**64:
            raise ValueError("seed: expected an unsigned 64-bit integer")
        if not isinstance(self.settings, Mapping):
            raise ValueError("settings: expected a JSON object")
        object.__setattr__(self, "settings", freeze_json(self.settings))


@dataclass(frozen=True)
class Artifact:
    kind: str
    path: str

    def __post_init__(self):
        require_text(self.kind, "artifact kind")
        require_text(self.path, "artifact path")
        path = PurePosixPath(self.path)
        if (not path.parts or path.is_absolute() or path.as_posix() != self.path
                or ".." in path.parts or "\\" in self.path or PureWindowsPath(self.path).drive
                or ":" in self.path):
            raise ValueError("artifact path: expected a relative POSIX path within the run folder")


@dataclass(frozen=True)
class Versions:
    code: str | None = None
    controller: str | None = None
    model: str | None = None

    def __post_init__(self):
        for key, value in vars(self).items():
            if value is not None:
                require_text(value, key)


@dataclass(frozen=True)
class TrialRun:
    run_id: str
    project_id: str | None
    inputs: tuple[TrialInput, ...]
    state: str = "preparing"
    finished_trials: int = 0
    reason: str | None = None
    artifacts: tuple[Artifact, ...] = ()
    versions: Versions = field(default_factory=Versions)

    def __post_init__(self):
        require_text(self.run_id, "run ID")
        if self.project_id is not None:
            require_text(self.project_id, "project ID")
        if not isinstance(self.inputs, tuple) or not self.inputs or not all(
                isinstance(item, TrialInput) for item in self.inputs):
            raise ValueError("inputs: expected one or more trials")
        if not isinstance(self.state, str) or self.state not in TRANSITIONS:
            raise ValueError("unknown run state")
        if type(self.finished_trials) is not int or not 0 <= self.finished_trials <= len(self.inputs):
            raise ValueError("finished_trials: invalid count")
        if self.state == "preparing" and self.finished_trials:
            raise ValueError("preparing run cannot contain finished trials")
        if self.state == "completed" and self.finished_trials != len(self.inputs):
            raise ValueError("completed run must contain all trials")
        if self.state in ("cancelled", "failed"):
            require_text(self.reason, "exit reason")
        elif self.reason is not None:
            raise ValueError("exit reason is only used for cancelled or failed runs")
        if not isinstance(self.versions, Versions):
            raise ValueError("versions: expected Versions")
        if not isinstance(self.artifacts, tuple) or not all(isinstance(item, Artifact) for item in self.artifacts):
            raise ValueError("artifacts: expected artifact references")
        if len({item.path for item in self.artifacts}) != len(self.artifacts):
            raise ValueError("duplicate artifact path")

    def update(self, state, *, finished_trials=None, reason=None, artifacts=None, versions=None):
        allowed = TRANSITIONS[self.state] | ({"running"} if self.state == "running" else set())
        if not isinstance(state, str) or state not in allowed:
            raise ValueError(f"invalid run transition: {self.state} -> {state}")
        count = self.finished_trials if finished_trials is None else finished_trials
        if type(count) is not int or count < self.finished_trials:
            raise ValueError("run progress cannot decrease")
        if self.state == "preparing" and count != 0:
            raise ValueError("preparing run cannot register finished trials")
        if artifacts is not None:
            incoming = replace(self, artifacts=artifacts).artifacts
            retained = {item.path: item for item in self.artifacts}
            for item in incoming:
                if item.path in retained and retained[item.path] != item:
                    raise ValueError("completed artifact kind cannot change")
                retained[item.path] = item
            artifacts = tuple(retained.values())
        return replace(self, state=state, finished_trials=count, reason=reason,
                       artifacts=self.artifacts if artifacts is None else artifacts,
                       versions=self.versions if versions is None else versions)

    def to_json(self):
        inputs = [{**vars(item), "settings": thaw_json(item.settings)} for item in self.inputs]
        document = {**vars(self), "inputs": inputs, "artifacts": [asdict(item) for item in self.artifacts],
                    "versions": asdict(self.versions)}
        return json.dumps({"schema": SCHEMA, "version": VERSION, **document},
                          ensure_ascii=False, allow_nan=False) + "\n"

    @classmethod
    def from_json(cls, text):
        obj = json.loads(text)
        if (not isinstance(obj, dict) or obj.get("schema") != SCHEMA
                or type(obj.get("version")) is not int or obj["version"] != VERSION):
            raise ValueError("unsupported trial run schema/version")
        del obj["schema"], obj["version"]
        try:
            if not isinstance(obj["inputs"], list) or not isinstance(obj["artifacts"], list):
                raise ValueError("inputs and artifacts must be JSON arrays")
            obj["inputs"] = tuple(TrialInput(**item) for item in obj["inputs"])
            obj["artifacts"] = tuple(Artifact(**item) for item in obj["artifacts"])
            obj["versions"] = Versions(**obj["versions"])
            return cls(**obj)
        except (TypeError, KeyError) as error:
            raise ValueError("invalid trial run fields") from error
