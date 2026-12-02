"""Project-scoped extension registry.

Manifest and local preferences are isolated by project ID.
No external code is executed.
"""

from dataclasses import dataclass
import json

import project_store as store
from project_extension_manifest import (
    ExtensionSpec,
    ID_PATTERN,
    load_manifest,
)

SETTINGS_FORMAT = "cansat-lab-extension-settings-v1"
MAX_SETTINGS_BYTES = 16384


@dataclass(frozen=True)
class RegistryEntry:
    spec: ExtensionSpec
    enabled: bool


def paths(project_id):
    project = store.read_project(project_id)
    folder = store._safe_chain(
        project.directory / ".extensions"
    )
    return (
        store._safe_chain(folder / "manifest.json"),
        store._safe_chain(folder / "settings.json"),
    )


def available(project_id):
    manifest, _ = paths(project_id)

    if not manifest.exists():
        return ()

    return load_manifest(manifest)


def read_enabled(project_id):
    _, target = paths(project_id)

    if not target.exists():
        return frozenset()

    if not target.is_file():
        raise ValueError("拡張設定がファイルではありません")

    if target.stat().st_size > MAX_SETTINGS_BYTES:
        raise ValueError("拡張設定が大きすぎます")

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("拡張設定を読み取れません") from exc

    if not isinstance(data, dict):
        raise ValueError("拡張設定の形式が不正です")

    if set(data) != {"format", "project_id", "enabled"}:
        raise ValueError("拡張設定の項目が不正です")

    if data["format"] != SETTINGS_FORMAT:
        raise ValueError("拡張設定のバージョンが不正です")

    if data["project_id"] != project_id:
        raise ValueError("別プロジェクトの設定です")

    enabled = data["enabled"]

    if not isinstance(enabled, list) or len(enabled) > 32:
        raise ValueError("有効化一覧が不正です")

    if any(
        not isinstance(item, str)
        or not ID_PATTERN.fullmatch(item)
        for item in enabled
    ):
        raise ValueError("拡張IDが不正です")

    if len(enabled) != len(set(enabled)):
        raise ValueError("拡張IDが重複しています")

    return frozenset(enabled)


def list_entries(project_id):
    specifications = available(project_id)
    enabled = read_enabled(project_id)

    return tuple(
        RegistryEntry(spec, spec.id in enabled)
        for spec in specifications
    )


def set_enabled(project_id, extension_ids):
    if not isinstance(extension_ids, (list, tuple)):
        raise ValueError("拡張IDの一覧を指定してください")

    requested = list(extension_ids)

    if any(
        not isinstance(item, str)
        for item in requested
    ):
        raise ValueError("拡張IDが不正です")

    if len(requested) != len(set(requested)):
        raise ValueError("拡張IDが重複しています")

    allowed = {
        spec.id for spec in available(project_id)
    }

    if not set(requested) <= allowed:
        raise ValueError("未登録の拡張機能は有効化できません")

    _, target = paths(project_id)

    store.atomic_json(
        target,
        {
            "format": SETTINGS_FORMAT,
            "project_id": project_id,
            "enabled": sorted(requested),
        },
    )
