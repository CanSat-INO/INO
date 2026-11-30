"""REGULUSの保存済み2実験を読み取り専用で比較する。"""

import argparse
import math
import re
from pathlib import Path

from regulus_run_history import scan_history


RUN_ID_PATTERN = re.compile(r"run_[0-9a-f]{32}")

CONDITIONS = (
    ("goal_lat", "ゴール緯度", "deg"),
    ("goal_lon", "ゴール経度", "deg"),
    ("start_mode", "開始位置指定方法", ""),
    ("start_lat", "開始緯度", "deg"),
    ("start_lon", "開始経度", "deg"),
    ("initial_distance_m", "初期距離", "m"),
    ("initial_heading_deg", "初期方位", "deg"),
    ("forward_speed_m_s", "前進速度", "m/s"),
    ("turn_rate_deg_s", "旋回速度", "deg/s"),
    ("dt_ms", "制御周期", "ms"),
    ("max_time_s", "最大時間", "s"),
    ("goal_radius_m", "ゴール判定半径", "m"),
)

METRICS = (
    ("elapsed_s", "終了時間", "s"),
    ("final_distance_m", "最終ゴール距離", "m"),
    ("samples", "記録ステップ数", ""),
    ("final_state", "最終状態", ""),
    ("final_motor", "最終モーター", ""),
)


def _same(a, b):
    if (
        isinstance(a, (int, float))
        and not isinstance(a, bool)
        and isinstance(b, (int, float))
        and not isinstance(b, bool)
    ):
        return (
            math.isfinite(a)
            and math.isfinite(b)
            and math.isclose(
                a, b, rel_tol=0.0, abs_tol=1e-10
            )
        )

    return a == b


def _row(key, label, unit, a, b):
    return {
        "key": key,
        "label": label,
        "unit": unit,
        "a": a,
        "b": b,
        "different": not _same(a, b),
    }


def compare_runs(folder, first_id, second_id):
    """保存済み2実験の設定差分と結果を取得する。"""
    for run_id in (first_id, second_id):
        if not RUN_ID_PATTERN.fullmatch(run_id):
            raise ValueError("実験IDの形式が不正です")

    if first_id == second_id:
        raise ValueError(
            "異なる2件の実験を選択してください"
        )

    records, warnings = scan_history(folder)
    indexed = {
        record["run_id"]: record
        for record in records
    }

    if first_id not in indexed or second_id not in indexed:
        raise ValueError(
            "比較対象が履歴に存在しません。"
            f" 読み込み警告: {len(warnings)}件"
        )

    a = indexed[first_id]
    b = indexed[second_id]

    for record in (a, b):
        if record["status"] not in {
            "PASS", "NOT_REACHED"
        }:
            raise ValueError(
                "比較できるのは完了済み走行です"
            )

        if not isinstance(record["summary"], dict):
            raise ValueError(
                "走行結果の要約がありません"
            )

    conditions = [
        _row(
            key,
            label,
            unit,
            a["settings"].get(key),
            b["settings"].get(key),
        )
        for key, label, unit in CONDITIONS
    ]

    metrics = [
        _row(
            key,
            label,
            unit,
            a["summary"].get(key),
            b["summary"].get(key),
        )
        for key, label, unit in METRICS
    ]

    same_goal = (
        a["settings"].get("goal_lat") is not None
        and a["settings"].get("goal_lon") is not None
        and _same(
            a["settings"].get("goal_lat"),
            b["settings"].get("goal_lat"),
        )
        and _same(
            a["settings"].get("goal_lon"),
            b["settings"].get("goal_lon"),
        )
    )

    changed = [
        row["key"]
        for row in conditions
        if row["different"]
    ]

    return {
        "run_a": a,
        "run_b": b,
        "conditions": conditions,
        "metrics": metrics,
        "changed_conditions": changed,
        "same_goal": same_goal,
    }


def _display(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("first_id")
    parser.add_argument("second_id")
    args = parser.parse_args()

    folder = (
        Path(__file__).resolve().parent
        / "closed_loop_runs"
    )

    result = compare_runs(
        folder, args.first_id, args.second_id
    )

    print("===== REGULUS 実験比較 =====")
    print("実験A:", args.first_id)
    print("実験B:", args.second_id)
    print("A判定:", result["run_a"]["status"])
    print("B判定:", result["run_b"]["status"])

    print("\n===== 異なる実験条件 =====")

    differences = [
        row for row in result["conditions"]
        if row["different"]
    ]

    if not differences:
        print("記録上の設定差分はありません")

    for row in differences:
        print(
            f'{row["label"]}: '
            f'A={_display(row["a"])} '
            f'B={_display(row["b"])} '
            f'{row["unit"]}'
        )

    print("\n===== 走行結果 =====")

    for row in result["metrics"]:
        print(
            f'{row["label"]}: '
            f'A={_display(row["a"])} '
            f'B={_display(row["b"])} '
            f'{row["unit"]}'
        )

    print("\n===== 比較上の注意 =====")

    if result["same_goal"]:
        print("ゴール座標: 同一")
    else:
        print(
            "ゴール座標が異なるため、"
            "軌跡の重ね合わせには座標変換が必要です"
        )

    if len(result["changed_conditions"]) > 1:
        print(
            "複数の条件が異なります。"
            "結果の差を特定の1条件の効果とは断定できません。"
        )


if __name__ == "__main__":
    main()
