"""同じ2実験を使用した保存済み比較結果を検索する。"""

import re

from regulus_comparison_history import (
    RUN_PATTERN,
    scan_comparison_history,
)


def find_matching_comparisons(parent, first_id, second_id):
    """A/Bの順番を問わず、同じ実験ペアを検索する。"""

    if first_id == second_id:
        raise ValueError("異なる2実験を指定してください")

    for run_id in (first_id, second_id):
        if not isinstance(run_id, str) or not re.fullmatch(
            RUN_PATTERN, run_id
        ):
            raise ValueError("実験IDが不正です")

    records, warnings = scan_comparison_history(parent)

    selected_pair = frozenset((first_id, second_id))

    matches = [
        record
        for record in records
        if frozenset((
            record["run_a_id"],
            record["run_b_id"],
        )) == selected_pair
    ]

    return matches, warnings
