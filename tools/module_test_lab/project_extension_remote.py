"""Read-only discovery of project-specific GitHub extensions.

Never downloads executable code, installs packages, enables
extensions, or modifies the project's existing settings.
"""

from dataclasses import dataclass
import hashlib
import json

import project_store as store
import project_settings
from project_auto_core import ProjectAPI
from project_extension_manifest import (
    MAX_BYTES,
    parse_manifest,
)

REMOTE_PATH = "cansat-lab-extensions/manifest.json"


@dataclass(frozen=True)
class RemoteManifest:
    project_id: str
    repository: str
    branch: str
    found: bool
    sha256: str
    extensions: tuple


def _reject_duplicate_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("JSONに重複した項目があります")
        value[key] = item
    return value


def fetch_project_manifest(project_id):
    """Inspect the selected project's configured repository.

    This function performs GitHub GET requests only.
    """

    store.read_project(project_id)
    settings = project_settings.read(project_id)

    repository = settings["repository"]
    branch = settings["branch"]

    if not repository:
        raise ValueError(
            "先にプロジェクトのGitHub共有先を設定してください"
        )

    api = ProjectAPI(
        repository=repository,
        branch=branch,
    )

    raw = api._get_file(REMOTE_PATH)

    if raw is None:
        return RemoteManifest(
            project_id, repository, branch, False, "", ()
        )

    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError(
            "GitHubの拡張設定が大きすぎるか不正です"
        )

    try:
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            "GitHubの拡張設定を読み取れません"
        ) from exc

    extensions = parse_manifest(data)

    return RemoteManifest(
        project_id=project_id,
        repository=repository,
        branch=branch,
        found=True,
        sha256=hashlib.sha256(raw).hexdigest(),
        extensions=extensions,
    )
