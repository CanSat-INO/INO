"""保存済みREGULUS比較結果を再表示するGUI。"""

from html.parser import HTMLParser
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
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

from regulus_comparison_history import scan_comparison_history


GRAPHS = (
    ("trajectory_comparison.svg", "2D走行軌跡"),
    ("distance_comparison.svg", "ゴール距離"),
)


class SavedTableParser(HTMLParser):
    """保存済みHTMLの最初の比較表だけを読み取る。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.seen_table = False
        self.in_table = False
        self.row = None
        self.cell = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "table" and not self.seen_table:
            self.in_table = True
            self.seen_table = True
        elif self.in_table and tag == "tr":
            self.row = []
        elif (
            self.in_table
            and self.row is not None
            and tag in ("td", "th")
        ):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if (
            tag in ("td", "th")
            and self.cell is not None
            and self.row is not None
        ):
            self.row.append("".join(self.cell).strip())
            self.cell = None

        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None

        elif tag == "table" and self.in_table:
            self.in_table = False


def read_saved_table(path):
    """HTMLを実行せず、比較表の文字だけを取得する。"""
    path = Path(path)

    if path.is_symlink() or not path.is_file():
        raise ValueError("比較HTMLがありません")

    if path.stat().st_size > 256 * 1024:
        raise ValueError("比較HTMLが大きすぎます")

    parser = SavedTableParser()
    parser.feed(path.read_text(encoding="utf-8"))

    return parser.rows


class RegulusComparisonHistoryDialog(QDialog):
    """比較結果の閲覧専用ウィンドウ。"""

    def __init__(self, history_folder, parent=None):
        super().__init__(parent)

        self.history_folder = Path(history_folder).expanduser()
        self.records = []
        self.graph_widgets = {}

        self.setWindowTitle(
            "REGULUS 保存済み比較履歴（読み取り専用）"
        )
        self.resize(1200, 920)

        layout = QVBoxLayout(self)

        title = QLabel("REGULUS 保存済み比較履歴")
        title.setStyleSheet(
            "font-size:19px;font-weight:bold;"
        )
        layout.addWidget(title)

        description = QLabel(
            "過去に生成した比較グラフと比較表を表示します。"
            "元データの変更や比較計算の再実行は行いません。"
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        toolbar = QHBoxLayout()

        self.refresh_button = QPushButton("履歴を再読み込み")
        self.refresh_button.clicked.connect(
            self.reload_history
        )
        toolbar.addWidget(self.refresh_button)

        toolbar.addStretch()

        close_button = QPushButton("閉じる")
        close_button.clicked.connect(self.accept)
        toolbar.addWidget(close_button)

        layout.addLayout(toolbar)

        self.status_label = QLabel()
        layout.addWidget(self.status_label)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([
            "フォルダ更新日時 (JST)",
            "比較ID",
            "実験A",
            "実験B",
        ])
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setAlternatingRowColors(True)
        self.table.setMaximumHeight(180)
        self.table.itemSelectionChanged.connect(
            self.show_selected
        )
        layout.addWidget(self.table)

        self.details = QLabel("比較結果を選択してください")
        self.details.setWordWrap(True)
        layout.addWidget(self.details)

        self.tabs = QTabWidget()

        for filename, label in GRAPHS:
            viewer = QSvgWidget()
            viewer.renderer().setAspectRatioMode(
                Qt.AspectRatioMode.KeepAspectRatio
            )
            self.graph_widgets[filename] = viewer
            self.tabs.addTab(viewer, label)

        self.comparison_table = QTableWidget(0, 4)
        self.comparison_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.comparison_table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.comparison_table.setAlternatingRowColors(True)
        self.tabs.addTab(
            self.comparison_table,
            "保存済み比較表",
        )

        layout.addWidget(self.tabs, stretch=1)

        self.reload_history()

    def clear_content(self):
        for index, (filename, _) in enumerate(GRAPHS):
            self.graph_widgets[filename].load(QByteArray())
            self.tabs.setTabEnabled(index, False)

        self.comparison_table.setRowCount(0)
        self.tabs.setTabEnabled(2, False)

    def reload_history(self):
        try:
            records, warnings = scan_comparison_history(
                self.history_folder
            )
        except (OSError, ValueError, TypeError) as exc:
            records, warnings = [], [str(exc)]

        self.records = records
        self.table.blockSignals(True)
        self.table.setRowCount(len(records))

        for row, record in enumerate(records):
            values = (
                record["updated_at_jst"],
                record["comparison_id"],
                record["run_a_id"],
                record["run_b_id"],
            )

            for column, value in enumerate(values):
                self.table.setItem(
                    row,
                    column,
                    QTableWidgetItem(value),
                )

        self.table.blockSignals(False)
        self.table.resizeColumnsToContents()

        message = f"保存済み比較結果: {len(records)}件"

        if warnings:
            message += f" / 読み込み不可: {len(warnings)}件"
            message += "（" + warnings[0][:100] + "）"

        self.status_label.setText(message)
        self.clear_content()

        if records:
            self.table.setCurrentCell(0, 0)
            self.show_selected()
        else:
            self.details.setText(
                "保存済みの比較結果はありません"
            )

    def show_selected(self):
        row = self.table.currentRow()

        if not 0 <= row < len(self.records):
            return

        record = self.records[row]
        folder = record["folder"]

        self.clear_content()

        self.details.setText(
            "比較ID: " + record["comparison_id"]
            + "\n実験A: " + record["run_a_id"]
            + "\n実験B: " + record["run_b_id"]
        )

        if folder.is_symlink() or not folder.is_dir():
            return

        first_tab = None

        for index, (filename, _) in enumerate(GRAPHS):
            path = folder / filename

            if path.is_symlink() or not path.is_file():
                continue

            viewer = self.graph_widgets[filename]
            viewer.load(str(path))

            if viewer.renderer().isValid():
                self.tabs.setTabEnabled(index, True)

                if first_tab is None:
                    first_tab = index

        try:
            rows = read_saved_table(folder / "index.html")
        except (OSError, ValueError, UnicodeError):
            rows = []

        if rows:
            headers = rows[0]
            self.comparison_table.setColumnCount(
                len(headers)
            )
            self.comparison_table.setHorizontalHeaderLabels(
                headers
            )
            self.comparison_table.setRowCount(
                len(rows) - 1
            )

            for i, values in enumerate(rows[1:]):
                for j, value in enumerate(values[:len(headers)]):
                    self.comparison_table.setItem(
                        i, j,
                        QTableWidgetItem(value),
                    )

            self.comparison_table.resizeColumnsToContents()
            self.tabs.setTabEnabled(2, True)

            if first_tab is None:
                first_tab = 2

        if first_tab is not None:
            self.tabs.setCurrentIndex(first_tab)
