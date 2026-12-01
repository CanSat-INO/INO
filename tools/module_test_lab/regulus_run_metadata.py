"""REGULUS閉ループ試験の条件・結果JSON保存。"""

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path


SCHEMA_VERSION = 1

RESULT_STATUSES = {
    "PASS",
    "NOT_REACHED",
    "ERROR",
    "CANCELLED",
}


def _now_utc():
    return datetime.now(timezone.utc).isoformat()


def _write_new_json(path, data):
    """既存ファイルを上書きせず、JSONを保存する。"""
    path = Path(path)

    # ファイルを作る前にJSONへの変換を検証
    content = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ) + "\n"

    # xモード: 既存ファイルは上書きしない
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)

    return path


def write_settings(path, project, settings):
    """実際に走行へ渡す設定値を保存する。"""
    if not isinstance(settings, dict):
        raise ValueError("settingsは辞書で指定してください")

    record = {
        "schema_version": SCHEMA_VERSION,
        "record_type": "regulus_closed_loop_settings",
        "created_at_utc": _now_utc(),
        "project": str(Path(project).expanduser().resolve()),
        "settings": settings,
    }

    return _write_new_json(path, record)


def read_csv_summary(csv_path):
    """CSVから実際の走行結果を読み取り、要約する。"""
    csv_path = Path(csv_path)

    if not csv_path.is_file():
        return None

    required = {
        "time_ms",
        "distance_m",
        "state",
        "motor",
    }

    first = None
    last = None
    count = 0

    with csv_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as stream:
        reader = csv.DictReader(stream)

        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CSVに必要な列がありません")

        for row in reader:
            if first is None:
                first = row

            last = row
            count += 1

    if count == 0:
        return None

    start_time = int(first["time_ms"])
    end_time = int(last["time_ms"])

    first_distance = float(first["distance_m"])
    final_distance = float(last["distance_m"])

    if (
        end_time < start_time
        or not math.isfinite(first_distance)
        or not math.isfinite(final_distance)
        or first_distance < 0
        or final_distance < 0
    ):
        raise ValueError("CSVの走行結果に不正な値があります")

    return {
        "samples": count,
        "elapsed_s": (end_time - start_time) / 1000.0,
        "initial_distance_m": first_distance,
        "final_distance_m": final_distance,
        "final_state": int(last["state"]),
        "final_motor": int(last["motor"]),
    }


def write_result(
    path,
    *,
    status,
    csv_path=None,
    plots_path=None,
    detail=None,
):
    """終了状態と実際のCSV測定値を保存する。"""
    if status not in RESULT_STATUSES:
        raise ValueError("未知の試験結果です: " + str(status))

    summary = (
        read_csv_summary(csv_path)
        if csv_path is not None
        else None
    )

    if status == "PASS":
        if (
            summary is None
            or summary["final_state"] != 6
            or summary["final_motor"] != 0
            or summary["final_distance_m"] > 5.0
        ):
            raise ValueError(
                "CSVがゴール到達を示していません"
            )

    if status == "NOT_REACHED":
        if (
            summary is None
            or summary["final_state"] == 6
        ):
            raise ValueError(
                "CSVが未到達状態を示していません"
            )

    csv_file = (
        Path(csv_path)
        if csv_path is not None
        else None
    )

    plots_folder = (
        Path(plots_path)
        if plots_path is not None
        else None
    )

    plot_files = []

    if plots_folder is not None and plots_folder.is_dir():
        for name in (
            "trajectory.svg",
            "distance.svg",
            "heading.svg",
            "index.html",
        ):
            if (plots_folder / name).is_file():
                plot_files.append(name)

    record = {
        "schema_version": SCHEMA_VERSION,
        "record_type": "regulus_closed_loop_result",
        "created_at_utc": _now_utc(),
        "status": status,
        "detail": detail,
        "csv_file": (
            csv_file.name
            if csv_file is not None and csv_file.is_file()
            else None
        ),
        "plots_folder": (
            plots_folder.name
            if plots_folder is not None and plots_folder.is_dir()
            else None
        ),
        "plot_files": plot_files,
        "summary": summary,
    }

    return _write_new_json(path, record)
