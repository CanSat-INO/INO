"""保存済みREGULUS比較結果の読み取り専用一覧。"""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path


COMPARE_PATTERN = re.compile(
    r"compare_[0-9a-f]{32}"
)

RUN_PATTERN = r"run_[0-9a-f]{32}"

GRAPH_FILES = (
    "trajectory_comparison.svg",
    "distance_comparison.svg",
)

REQUIRED_FILES = GRAPH_FILES + ("index.html",)


def _read_one(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("通常の比較フォルダではありません")

    for name in REQUIRED_FILES:
        path = folder / name

        if path.is_symlink() or not path.is_file():
            raise ValueError(f"必要なファイルがありません: {name}")

        max_size = (
            256 * 1024
            if name == "index.html"
            else 32 * 1024 * 1024
        )

        if path.stat().st_size > max_size:
            raise ValueError(f"ファイルが大きすぎます: {name}")

    # 既存のHTMLから、記録された実験IDを読み取る
    page = (
        folder / "index.html"
    ).read_text(encoding="utf-8")

    ids = []

    for label in ("A", "B"):
        match = re.search(
            rf"<p>\s*実験{label}:\s*"
            rf"({RUN_PATTERN})\s*</p>",
            page,
        )

        if match is None:
            raise ValueError(
                f"実験{label}のIDを読み取れません"
            )

        ids.append(match.group(1))

    if ids[0] == ids[1]:
        raise ValueError("同じ実験IDが2回指定されています")

    updated_ns = folder.stat().st_mtime_ns

    jst = timezone(timedelta(hours=9))
    updated = datetime.fromtimestamp(
        updated_ns / 1_000_000_000,
        tz=timezone.utc,
    ).astimezone(jst)

    return {
        "comparison_id": folder.name,
        "run_a_id": ids[0],
        "run_b_id": ids[1],
        "folder": folder,
        "updated_at_jst": updated.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "updated_ns": updated_ns,
        "graph_files": GRAPH_FILES,
    }


def scan_comparison_history(parent):
    """比較結果一覧と読み込み警告を返す。"""
    parent = Path(parent).expanduser()

    if parent.is_symlink():
        raise ValueError(
            "比較履歴フォルダのリンクは読み込みません"
        )

    if not parent.exists():
        return [], []

    if not parent.is_dir():
        raise ValueError(
            "比較履歴の保存先がフォルダではありません"
        )

    records = []
    warnings = []

    for folder in parent.iterdir():
        if COMPARE_PATTERN.fullmatch(folder.name) is None:
            continue

        try:
            records.append(_read_one(folder))
        except (
            OSError,
            ValueError,
            TypeError,
            UnicodeError,
        ) as exc:
            warnings.append(
                f"{folder.name}: {exc}"
            )

    records.sort(
        key=lambda record: (
            record["updated_ns"],
            record["comparison_id"],
        ),
        reverse=True,
    )

    return records, warnings


if __name__ == "__main__":
    parent = (
        Path(__file__).resolve().parent
        / "closed_loop_runs"
        / "comparisons"
    )

    records, warnings = scan_comparison_history(parent)

    print("===== REGULUS 保存済み比較履歴 =====")
    print("比較結果:", len(records), "件")

    for record in records:
        print()
        print("比較ID:", record["comparison_id"])
        print("実験A:", record["run_a_id"])
        print("実験B:", record["run_b_id"])
        print(
            "フォルダ更新日時 (JST):",
            record["updated_at_jst"],
        )
        print("グラフ:", len(record["graph_files"]), "種類")

    if warnings:
        print()
        print("===== 読み込み警告 =====")
        for warning in warnings:
            print(warning)
