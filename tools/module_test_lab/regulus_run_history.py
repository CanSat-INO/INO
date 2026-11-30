"""REGULUS閉ループ走行の保存済み履歴を読み取る。"""

import json
import re
from pathlib import Path

SCHEMA_VERSION = 1

VALID_STATUSES = {
    "PASS",
    "NOT_REACHED",
    "ERROR",
    "CANCELLED",
}

RUN_PATTERN = re.compile(
    r"^(run_[0-9a-f]{32})_settings\.json$"
)

PLOT_NAMES = (
    "trajectory.svg",
    "distance.svg",
    "heading.svg",
)


def _read_json(path):
    """通常のJSONファイルだけを読み取る。"""
    path = Path(path)

    if path.is_symlink():
        raise ValueError("シンボリックリンクは読み込みません")

    if not path.is_file():
        raise FileNotFoundError(path)

    if path.stat().st_size > 256 * 1024:
        raise ValueError("JSONファイルが大きすぎます")

    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)

    if not isinstance(data, dict):
        raise ValueError("JSONのルートは辞書が必要です")

    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("未対応のJSON形式です")

    return data


def _read_one(folder, settings_path, run_id):
    """実験IDから対応する記録を読み込む。"""
    settings_data = _read_json(settings_path)

    if (
        settings_data.get("record_type")
        != "regulus_closed_loop_settings"
    ):
        raise ValueError("設定JSONの種類が不正です")

    settings = settings_data.get("settings")

    if not isinstance(settings, dict):
        raise ValueError("設定値が辞書ではありません")

    result_path = folder / f"{run_id}_result.json"
    csv_path = folder / f"{run_id}.csv"
    plots_path = folder / f"{run_id}_plots"

    if csv_path.is_symlink() or plots_path.is_symlink():
        raise ValueError("結果の参照先がシンボリックリンクです")

    if result_path.exists() or result_path.is_symlink():
        result_data = _read_json(result_path)

        if (
            result_data.get("record_type")
            != "regulus_closed_loop_result"
        ):
            raise ValueError("結果JSONの種類が不正です")

        status = result_data.get("status")

        if status not in VALID_STATUSES:
            raise ValueError("結果ステータスが不正です")

        summary = result_data.get("summary")

        if summary is not None and not isinstance(summary, dict):
            raise ValueError("走行結果の要約が不正です")

        # JSON内のパスを信頼せず、実験IDから参照先を決定
        stored_csv = result_data.get("csv_file")
        stored_plots = result_data.get("plots_folder")

        if stored_csv not in (None, csv_path.name):
            raise ValueError("CSVの実験IDが一致しません")

        if stored_plots not in (None, plots_path.name):
            raise ValueError("グラフの実験IDが一致しません")

        if status in {"PASS", "NOT_REACHED"}:
            if summary is None or not csv_path.is_file():
                raise ValueError(
                    "走行結果またはCSVが不足しています"
                )

    else:
        status = "INCOMPLETE"
        summary = None

    plot_files = []

    if plots_path.is_dir():
        for name in PLOT_NAMES:
            path = plots_path / name

            if path.is_file() and not path.is_symlink():
                plot_files.append(name)

    return {
        "run_id": run_id,
        "created_at_utc": str(
            settings_data.get("created_at_utc", "")
        ),
        "status": status,
        "settings": settings,
        "summary": summary,
        "csv_path": (
            csv_path if csv_path.is_file() else None
        ),
        "plots_path": (
            plots_path if plots_path.is_dir() else None
        ),
        "plot_files": tuple(plot_files),
    }


def scan_history(folder):
    """実験履歴と、読み込めなかった記録の一覧を返す。"""
    folder = Path(folder).expanduser()

    if folder.is_symlink():
        raise ValueError(
            "履歴フォルダのシンボリックリンクは禁止します"
        )

    if not folder.exists():
        return [], []

    if not folder.is_dir():
        raise ValueError("履歴の保存先がフォルダではありません")

    records = []
    warnings = []

    for path in folder.glob("run_*_settings.json"):
        match = RUN_PATTERN.fullmatch(path.name)

        if match is None:
            continue

        run_id = match.group(1)

        try:
            record = _read_one(folder, path, run_id)
        except (OSError, ValueError, TypeError) as exc:
            warnings.append(f"{path.name}: {exc}")
            continue

        records.append(record)

    records.sort(
        key=lambda r: (
            r["created_at_utc"],
            r["run_id"],
        ),
        reverse=True,
    )

    return records, warnings


if __name__ == "__main__":
    folder = (
        Path(__file__).resolve().parent
        / "closed_loop_runs"
    )

    records, warnings = scan_history(folder)

    print("===== REGULUS 実験履歴 =====")
    print("履歴件数:", len(records))

    for record in records:
        summary = record["summary"] or {}
        settings = record["settings"]

        print()
        print("実験ID:", record["run_id"])
        print("判定:", record["status"])
        print(
            "初期距離:",
            settings.get("initial_distance_m"),
            "m",
        )
        print(
            "初期方位:",
            settings.get("initial_heading_deg"),
            "deg",
        )
        print(
            "終了時間:",
            summary.get("elapsed_s", "-"),
            "s",
        )
        print(
            "最終距離:",
            summary.get("final_distance_m", "-"),
            "m",
        )
        print("グラフ数:", len(record["plot_files"]))

    if warnings:
        print("\n===== 読み込み警告 =====")
        for message in warnings:
            print(message)
