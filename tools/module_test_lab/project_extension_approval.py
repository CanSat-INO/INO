"""Explicit approval of project extension metadata.

Does not execute code or install extensions.
Existing manifests are never overwritten.
"""

import project_store as store
from project_extension_manifest import FORMAT
from project_extension_registry import paths, available
from project_extension_remote import (
    RemoteManifest,
    fetch_project_manifest,
)


def approve_manifest(project_id, reviewed):
    """Import a previously reviewed, unchanged remote manifest."""

    if not isinstance(reviewed, RemoteManifest):
        raise ValueError("確認済みの拡張設定が必要です")

    if reviewed.project_id != project_id:
        raise ValueError("別プロジェクトの確認結果は使用できません")

    if not reviewed.found:
        raise ValueError("GitHubに拡張設定がありません")

    # Re-fetch: repository, branch, content and digest
    # must still match the review.
    latest = fetch_project_manifest(project_id)

    if latest != reviewed:
        raise ValueError(
            "GitHubの拡張設定または共有先が変更されました。"
            "内容を再確認してください"
        )

    manifest_path, _ = paths(project_id)

    if manifest_path.exists():
        existing = available(project_id)

        if existing == latest.extensions:
            return "unchanged"

        raise ValueError(
            "既存の拡張設定と異なります。"
            "安全のため自動上書きしません"
        )

    document = {
        "format": FORMAT,
        "extensions": [
            {
                "id": spec.id,
                "name": spec.name,
                "kind": spec.kind,
                "description": spec.description,
                "requires": list(spec.requires),
            }
            for spec in latest.extensions
        ],
    }

    store.atomic_json(manifest_path, document)

    return "imported"
