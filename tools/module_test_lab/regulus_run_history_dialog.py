"""REGULUSの保存済み走行実験を閲覧するGUI。"""

import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from regulus_run_history import scan_history


GRAPHS = (
    ("trajectory.svg", "2D走行軌跡"),
    ("distance.svg", "ゴール距離"),
    ("heading.svg", "機体方位・モーター"),
)


def format_run_datetime(value):
    """UTCの実験日時を日本時間へ変換する。"""
    try:
        dt = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )
    except (TypeError, ValueError):
        return "—"

    if dt.tzinfo is None:
        return "—"

    jst = timezone(timedelta(hours=9))

    return dt.astimezone(jst).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def format_number(value, digits=2):
    if isinstance(value, bool):
        return "—"

    if isinstance(value, (int, float)):
        if math.isfinite(value):
            return f"{value:.{digits}f}"

    return "—"


class RegulusRunHistoryDialog(QDialog):
    """記録を変更せず、条件・判定・グラフを表示する。"""

    def __init__(self, history_folder, parent=None):
        super().__init__(parent)

        self.history_folder = Path(history_folder).expanduser()
        self.records = []
        self.graph_widgets = {}
        self.graph_hints = {}

        self.setWindowTitle(
            "REGULUS 実験履歴（読み取り専用）"
        )
        self.resize(1150, 900)

        layout = QVBoxLayout(self)

        heading = QLabel("REGULUS 2D走行実験履歴")
        heading.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )
        layout.addWidget(heading)

        description = QLabel(
            "保存済みの試験条件と結果を確認します。"
            "実験の再実行や記録の書き換えは行いません。"
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        toolbar = QHBoxLayout()

        self.refresh_button = QPushButton("履歴を再読み込み")
        self.refresh_button.clicked.connect(
            self.reload_history
        )
        toolbar.addWidget(self.refresh_button)

        self.compare_button = QPushButton(
            "選択した2件を比較…"
        )
        self.compare_button.setEnabled(False)
        self.compare_button.clicked.connect(
            self.compare_selected_runs
        )
        toolbar.addWidget(self.compare_button)

        self.saved_comparisons_button = QPushButton(
            "保存済み比較履歴を開く…"
        )
        self.saved_comparisons_button.clicked.connect(
            self.open_saved_comparison_history
        )
        toolbar.addWidget(self.saved_comparisons_button)

        toolbar.addStretch()

        close_button = QPushButton("閉じる")
        close_button.clicked.connect(self.accept)
        toolbar.addWidget(close_button)

        layout.addLayout(toolbar)

        self.status_label = QLabel("履歴を読み込み中")
        layout.addWidget(self.status_label)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "日時 (JST)",
            "実験ID",
            "初期位置",
            "初期方位",
            "判定",
            "終了時間",
            "最終距離",
        ])
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(
            self.show_selected
        )
        self.table.itemSelectionChanged.connect(
            self.update_compare_button
        )

        self.table.setMaximumHeight(180)
        layout.addWidget(self.table, stretch=1)

        layout.addWidget(QLabel("選択した実験の記録"))

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(155)
        layout.addWidget(self.details)

        self.graph_tabs = QTabWidget()

        for filename, label in GRAPHS:
            page = QWidget()
            page_layout = QVBoxLayout(page)

            hint = QLabel("グラフはまだ選択されていません")
            page_layout.addWidget(hint)

            view = QSvgWidget(page)
            view.setMinimumHeight(220)
            page_layout.addWidget(view, stretch=1)

            self.graph_widgets[filename] = view
            self.graph_hints[filename] = hint

            index = self.graph_tabs.addTab(page, label)
            self.graph_tabs.setTabEnabled(index, False)

        layout.addWidget(self.graph_tabs, stretch=4)

        self.enlarge_button = QPushButton(
            "選択中のグラフを拡大表示…"
        )
        self.enlarge_button.clicked.connect(
            self.show_large_graph
        )
        self.enlarge_button.setEnabled(False)
        layout.addWidget(self.enlarge_button)

        self.reload_history()

    def clear_graphs(self):
        self.enlarge_button.setEnabled(False)

        for index, (filename, _) in enumerate(GRAPHS):
            self.graph_widgets[filename].load(QByteArray())
            self.graph_hints[filename].setText(
                "この実験のグラフはありません"
            )
            self.graph_tabs.setTabEnabled(index, False)

    def reload_history(self):
        try:
            records, warnings = scan_history(
                self.history_folder
            )
        except (OSError, ValueError, TypeError) as exc:
            records, warnings = [], [str(exc)]

        self.records = records

        self.table.blockSignals(True)
        self.table.setRowCount(len(records))

        for row, record in enumerate(records):
            settings = record["settings"]
            summary = record["summary"] or {}

            mode = settings.get("start_mode")

            if mode == "coordinates":
                start_label = "緯度経度指定"
            else:
                start_label = (
                    format_number(
                        settings.get("initial_distance_m")
                    )
                    + " m"
                )

            values = [
                format_run_datetime(record["created_at_utc"]),
                record["run_id"],
                start_label,
                format_number(
                    settings.get("initial_heading_deg"), 1
                ) + "°",
                record["status"],
                format_number(
                    summary.get("elapsed_s")
                ) + " s",
                format_number(
                    summary.get("final_distance_m"), 3
                ) + " m",
            ]

            for column, value in enumerate(values):
                self.table.setItem(
                    row, column,
                    QTableWidgetItem(value),
                )

        self.table.blockSignals(False)
        self.table.resizeColumnsToContents()

        message = f"読み込み済み: {len(records)}件"

        if warnings:
            message += f" / 読み込み不可: {len(warnings)}件"
            message += "（" + warnings[0][:100] + "）"

        self.status_label.setText(message)

        self.clear_graphs()
        self.details.clear()

        if records:
            self.table.setCurrentCell(0, 0)
            self.show_selected()
        else:
            self.details.setPlainText(
                "保存された実験記録はありません。"
            )

        self.update_compare_button()

    def open_saved_comparison_history(self):
        """過去の比較結果を閲覧する（再計算なし）。"""
        from regulus_comparison_history_dialog import (
            RegulusComparisonHistoryDialog,
        )

        folder = self.history_folder / "comparisons"

        dialog = RegulusComparisonHistoryDialog(
            folder, self
        )
        dialog.exec()

    def selected_run_ids(self):
        selected = self.table.selectionModel().selectedRows()

        rows = sorted({
            index.row() for index in selected
        })

        return [
            self.records[row]["run_id"]
            for row in rows
            if 0 <= row < len(self.records)
        ]

    def update_compare_button(self):
        selected = self.table.selectionModel().selectedRows()

        rows = {
            index.row() for index in selected
        }

        valid = (
            len(rows) == 2
            and all(
                0 <= row < len(self.records)
                and self.records[row]["status"]
                in {"PASS", "NOT_REACHED"}
                for row in rows
            )
        )

        self.compare_button.setEnabled(valid)

    def compare_selected_runs(self):
        run_ids = self.selected_run_ids()

        if len(run_ids) != 2:
            return

        from uuid import uuid4
        from PySide6.QtWidgets import QMessageBox

        from regulus_run_compare import compare_runs
        from regulus_run_compare_plot import generate_comparison
        from regulus_run_compare_dialog import (
            RegulusRunCompareDialog,
        )

        try:
            comparison = compare_runs(
                self.history_folder,
                run_ids[0],
                run_ids[1],
            )

            if not comparison["same_goal"]:
                raise ValueError(
                    "ゴール座標が異なるため比較できません"
                )

            parent = self.history_folder / "comparisons"

            if (
                self.history_folder.is_symlink()
                or parent.is_symlink()
            ):
                raise ValueError(
                    "リンク先への保存は禁止されています"
                )

            from regulus_comparison_match import (
                find_matching_comparisons,
            )

            matches, warnings = find_matching_comparisons(
                parent, run_ids[0], run_ids[1]
            )

            if matches:
                prompt = QMessageBox(self)
                prompt.setIcon(
                    QMessageBox.Icon.Question
                )
                prompt.setWindowTitle(
                    "保存済みの比較結果"
                )
                prompt.setText(
                    f"同じ2実験の比較結果が"
                    f"{len(matches)}件あります。"
                )
                prompt.setInformativeText(
                    "実験A・Bの順序が逆の記録も含みます。"
                    "既存の比較を開くか、"
                    "新しく作成するか選択してください。"
                )

                open_button = prompt.addButton(
                    "既存の比較を開く",
                    QMessageBox.ButtonRole.AcceptRole,
                )

                create_button = prompt.addButton(
                    "新しい比較を作成",
                    QMessageBox.ButtonRole.ActionRole,
                )

                prompt.addButton(
                    QMessageBox.StandardButton.Cancel
                )

                prompt.setDefaultButton(open_button)
                prompt.exec()

                clicked = prompt.clickedButton()

                if clicked is open_button:
                    from regulus_comparison_history_dialog import (
                        RegulusComparisonHistoryDialog,
                    )

                    history_dialog = (
                        RegulusComparisonHistoryDialog(
                            parent, self
                        )
                    )

                    latest_id = matches[0]["comparison_id"]

                    found_row = None

                    for row, saved in enumerate(
                        history_dialog.records
                    ):
                        if (
                            saved["comparison_id"]
                            == latest_id
                        ):
                            found_row = row
                            break

                    if found_row is None:
                        raise ValueError(
                            "保存済み比較結果を再読み込み"
                            "できませんでした"
                        )

                    history_dialog.table.setCurrentCell(
                        found_row, 0
                    )
                    history_dialog.exec()
                    return

                if clicked is not create_button:
                    return

            parent.mkdir(exist_ok=True)

            output = parent / (
                "compare_" + uuid4().hex
            )

            generate_comparison(
                self.history_folder,
                run_ids[0],
                run_ids[1],
                output,
            )

            dialog = RegulusRunCompareDialog(
                output, comparison, self
            )
            dialog.exec()

        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(
                self,
                "実験比較エラー",
                str(exc),
            )

    def show_selected(self):
        row = self.table.currentRow()

        if not 0 <= row < len(self.records):
            return

        record = self.records[row]
        settings = record["settings"]
        summary = record["summary"] or {}

        mode = settings.get("start_mode")

        if mode == "coordinates":
            start_description = (
                "直接座標指定: "
                + str(settings.get("start_lat"))
                + "°, "
                + str(settings.get("start_lon"))
                + "°"
            )
        else:
            start_description = (
                "ゴールの西側 "
                + format_number(
                    settings.get("initial_distance_m")
                )
                + " m"
            )

        lines = [
            "実験ID: " + record["run_id"],
            "実行日時 (JST): "
            + format_run_datetime(record["created_at_utc"]),
            "判定: " + record["status"],
            "開始位置: " + start_description,
            "ゴール緯度: "
            + str(settings.get("goal_lat", "—")),
            "ゴール経度: "
            + str(settings.get("goal_lon", "—")),
            "初期方位: "
            + str(settings.get("initial_heading_deg", "—"))
            + "°",
            "前進速度: "
            + str(settings.get("forward_speed_m_s", "—"))
            + " m/s",
            "旋回速度: "
            + str(settings.get("turn_rate_deg_s", "—"))
            + " °/s",
            "制御周期: "
            + str(settings.get("dt_ms", "—"))
            + " ms",
            "設定最大時間: "
            + str(settings.get("max_time_s", "—"))
            + " s",
            "実際の終了時間: "
            + format_number(summary.get("elapsed_s"))
            + " s",
            "最終ゴール距離: "
            + format_number(
                summary.get("final_distance_m"), 3
            )
            + " m",
            "最終ミッション状態: "
            + str(summary.get("final_state", "—")),
        ]

        self.details.setPlainText("\n".join(lines))

        self.clear_graphs()

        plots = record["plots_path"]

        if plots is None:
            return

        first_available = None

        for index, (filename, _) in enumerate(GRAPHS):
            if filename not in record["plot_files"]:
                continue

            path = plots / filename

            if path.is_symlink() or not path.is_file():
                continue

            view = self.graph_widgets[filename]
            view.load(str(path))

            if not view.renderer().isValid():
                self.graph_hints[filename].setText(
                    "SVGを読み込めませんでした"
                )
                continue

            view.renderer().setAspectRatioMode(
                Qt.AspectRatioMode.KeepAspectRatio
            )

            self.graph_hints[filename].setText(
                "保存済みグラフ（読み取り専用）"
            )
            self.graph_tabs.setTabEnabled(index, True)

            if first_available is None:
                first_available = index

        if first_available is not None:
            self.graph_tabs.setCurrentIndex(first_available)
            self.enlarge_button.setEnabled(True)

    def show_large_graph(self):
        """現在選択している保存済みSVGを拡大表示する。"""
        row = self.table.currentRow()
        index = self.graph_tabs.currentIndex()

        if not (0 <= row < len(self.records)):
            return

        if not (0 <= index < len(GRAPHS)):
            return

        if not self.graph_tabs.isTabEnabled(index):
            return

        record = self.records[row]
        folder = record["plots_path"]

        if folder is None or folder.is_symlink():
            return

        filename, label = GRAPHS[index]
        svg_path = folder / filename

        if svg_path.is_symlink() or not svg_path.is_file():
            return

        popup = QDialog(self)
        popup.setWindowTitle(
            "REGULUS 保存済みグラフ - " + label
        )
        popup.resize(1280, 880)

        popup_layout = QVBoxLayout(popup)

        viewer = QSvgWidget(popup)
        viewer.load(str(svg_path))

        if not viewer.renderer().isValid():
            return

        viewer.renderer().setAspectRatioMode(
            Qt.AspectRatioMode.KeepAspectRatio
        )

        popup_layout.addWidget(viewer, stretch=1)

        close_button = QPushButton("閉じる", popup)
        close_button.clicked.connect(popup.accept)
        popup_layout.addWidget(close_button)

        popup.exec()
