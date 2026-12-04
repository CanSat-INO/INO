"""Project ownership for simulation runs, independent of result file formats."""

from datetime import datetime, timezone
import json
from pathlib import Path

import project_store


MANIFEST = "lab-project.json"
_ACTIVE_PROJECT = object()


def mark_run(folder: Path, kind: str, *, project_id=_ACTIVE_PROJECT):
    """Record the caller's captured owner, or the active project for legacy callers."""
    if project_id is _ACTIVE_PROJECT:
        project_id = project_store.active_id()
    if project_id is not None and (
            not isinstance(project_id, str) or not project_store.ID_RE.fullmatch(project_id)):
        raise ValueError("Invalid simulation project ID")
    project_store.atomic_json(folder / MANIFEST, {
        "project_id": project_id,
        "kind": kind,
        "started_at": datetime.now(timezone.utc).isoformat(),
    })


def run_owner(folder: Path):
    """Old runs without a manifest belong to the unclassified view."""
    path = folder / MANIFEST
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 4096:
        raise ValueError("Invalid simulation manifest")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid simulation manifest")
    owner = data["project_id"]
    if owner is not None and (not isinstance(owner, str) or not project_store.ID_RE.fullmatch(owner)):
        raise ValueError("Invalid simulation project ID")
    return owner


def filter_rows(rows, show_all):
    result = []
    for row in rows:
        try:
            owner = run_owner(Path(row.get("owner_folder", row["folder"])))
        except (OSError, KeyError, ValueError):
            continue
        if show_all or owner == project_store.active_id():
            result.append({**row, "project_id": owner})
    return result
