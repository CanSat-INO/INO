"""Read-only validation of CanSat-lab extension manifests.

This module never imports or executes extension code.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import re

FORMAT = "cansat-lab-extensions-v1"
KINDS = frozenset(("launcher", "file", "stream", "panel"))
ID_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")
MAX_BYTES = 65536
MAX_EXTENSIONS = 32


@dataclass(frozen=True)
class ExtensionSpec:
    id: str
    name: str
    kind: str
    description: str
    requires: tuple[str, ...]


def _text(value, field, limit, required=True):
    if not isinstance(value, str):
        raise ValueError(f"{field}: 文字列が必要です")
    if len(value) > limit or any(ord(ch) < 32 for ch in value):
        raise ValueError(f"{field}: 不正な文字または長さです")
    result = value.strip()
    if required and not result:
        raise ValueError(f"{field}: 空欄にできません")
    return result


def _identifier(value, field):
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise ValueError(f"{field}: 不正なIDです")
    return value


def parse_manifest(value):
    if not isinstance(value, dict):
        raise ValueError("拡張設定はJSONオブジェクトが必要です")

    if set(value) != {"format", "extensions"}:
        raise ValueError("拡張設定の項目が不正です")

    if value["format"] != FORMAT:
        raise ValueError("未対応の拡張設定形式です")

    entries = value["extensions"]
    if not isinstance(entries, list) or len(entries) > MAX_EXTENSIONS:
        raise ValueError("拡張機能の一覧が不正です")

    result = []
    seen = set()

    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("拡張機能の定義が不正です")

        allowed = {"id", "name", "kind", "description", "requires"}
        if not {"id", "name", "kind"} <= set(entry):
            raise ValueError("拡張機能の必須項目がありません")
        if set(entry) - allowed:
            raise ValueError("未許可の設定項目があります")

        ext_id = _identifier(entry["id"], "拡張ID")
        if ext_id in seen:
            raise ValueError("拡張IDが重複しています")
        seen.add(ext_id)

        name = _text(entry["name"], "名称", 80)
        kind = entry["kind"]
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError("未対応の連携方式です")

        description = _text(
            entry.get("description", ""), "説明", 500, False
        )

        requires = entry.get("requires", [])
        if not isinstance(requires, list) or len(requires) > 16:
            raise ValueError("依存ソフト一覧が不正です")

        dependencies = tuple(
            _identifier(item, "依存ソフト") for item in requires
        )
        if len(set(dependencies)) != len(dependencies):
            raise ValueError("依存ソフトが重複しています")

        result.append(
            ExtensionSpec(
                ext_id, name, kind, description, dependencies
            )
        )

    return tuple(result)


def load_manifest(path):
    path = Path(path).absolute()

    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("シンボリックリンクは読み込めません")

    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("拡張設定ファイルがありません、または大きすぎます")

    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("JSONを読み取れません") from exc

    return parse_manifest(value)
