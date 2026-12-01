"""REGULUSの保存済み2実験を比較表示するGUI。"""

import math
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
)


GRAPHS = (
    ("trajectory_comparison.svg", "2D走行軌跡の比較"),
    ("distance_comparison.svg", "ゴール距離の比較"),
)


def display_value(value):
    if value is None:
        return "—"

    if isinstance(value, bool):
        return str(value)

    if isinstance(value, float):
        if not math.isfinite(value):
            return "—"
        return f"{value:.9g}"

    return str(value)


class RegulusRunCompareDialog(QDialog):
    """比較結果を読み取り専用で表示する。"""

    def __init__(
        self, output_folder, comparison, parent=None
    ):
        super().__init__(parent)

        self.output_folder = Path(output_folder)
        self.comparison = comparison
        self.graph_widgets = {}

        self.setWindowTitle("REGULUS 2実験の比較")
        self.resize(1250, 950)

        layout = QVBoxLayout(self)

        title = QLabel("REGULUS 2D走行実験比較")
        title.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )
        layout.addWidget(title)

        run_a = comparison["run_a"]
        run_b = comparison["run_b"]

        summary = QLabel(
            f'実験A：{run_a["status"]}　'
            f'／　実験B：{run_b["status"]}'
        )
        layout.addWidget(summary)

        count = len(comparison["changed_conditions"])

        warning = QLabel(
            f"異なる実験条件：{count}項目。"
            " 複数の条件が異なる場合、結果の差を"
            " 特定の1条件だけの効果とは判断できません。"
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        identifiers = QLabel(
            f'実験A：{run_a["run_id"]}\n'
            f'実験B：{run_b["run_id"]}'
        )
        identifiers.setWordWrap(True)
        layout.addWidget(identifiers)

        layout.addWidget(QLabel("実験条件・走行結果の比較"))

        rows = (
            comparison["conditions"]
            + comparison["metrics"]
        )

        self.table = QTableWidget(len(rows), 4)
        self.table.setHorizontalHeaderLabels([
            "項目", "実験A", "実験B", "単位"
        ])
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setMaximumHeight(300)

        for i, row in enumerate(rows):
            values = (
                row["label"],
                display_value(row["a"]),
                display_value(row["b"]),
                row["unit"],
            )

            for j, value in enumerate(values):
                item = QTableWidgetItem(value)

                if row["different"]:
                    item.setBackground(
                        QBrush(QColor("#fff0d7"))
                    )

                self.table.setItem(i, j, item)

        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(
            True
        )
        layout.addWidget(self.table)

        layout.addWidget(QLabel("比較グラフ"))

        self.graph_tabs = QTabWidget()

        for filename, label in GRAPHS:
            path = self.output_folder / filename

            if path.is_symlink() or not path.is_file():
                raise ValueError(
                    f"比較グラフがありません: {filename}"
                )

            viewer = QSvgWidget()
            viewer.load(str(path))

            if not viewer.renderer().isValid():
                raise ValueError(
                    f"SVGが不正です: {filename}"
                )

            viewer.renderer().setAspectRatioMode(
                Qt.AspectRatioMode.KeepAspectRatio
            )

            self.graph_widgets[filename] = viewer
            self.graph_tabs.addTab(viewer, label)

        layout.addWidget(self.graph_tabs, stretch=1)

        footer = QHBoxLayout()
        footer.addWidget(
            QLabel("比較結果は新しいフォルダに保存済みです")
        )
        footer.addStretch()

        close_button = QPushButton("閉じる")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)

        layout.addLayout(footer)
