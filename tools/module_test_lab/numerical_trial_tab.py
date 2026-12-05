"""Qt launcher and result viewer for the numerical trial CLI."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

import project_store
from simulation_runs import MANIFEST as PROJECT_MANIFEST, mark_run, run_owner
from trial_contract import MANIFEST, TrialRun

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "tools/sim_trials/run.py"
TITLE = "高速数値試験"
HISTORY_DIR = "numerical_trials"
PREVIEW_BYTES = 64 * 1024
STATUS = {
    "preparing": "準備・条件検証・ビルド中",
    "running": "試験中",
    "completed": "完了",
    "cancelled": "中断",
    "failed": "失敗",
}
EVENT_NAMES = {
    "descent_detected": "落下検知",
    "landing_candidate": "着地候補",
    "landing_confirmed": "着地確定",
}


SCENARIO_HINTS = {
    "crane": "標準のクレーン上昇・放出・降下・着地",
    "sway": "クレーン懸垂中に揺れがある",
    "opening": "パラシュートの開きが速い",
    "low": "低い高度から放出",
    "wind": "平均風と乱れがある",
    "ring": "着地後に振動と跳ね返りが続く",
    "sensor-faults": "GNSS・IMU・気圧計に欠損や遅延がある",
    "no-release": "放出が発生しない",
    "no-contact": "地表との接触が発生しない",
    "ascent-stop": "上昇を一度停止してから再開する",
    "long-wait": "上空待機が長い",
    "soft-landing": "早期のパラシュート展開と緩やかな着地",
}


def numerical_python():
    default = "/usr/bin/python3" if Path("/usr/bin/python3").is_file() else sys.executable
    return os.environ.get("CANSAT_NUMERICAL_PYTHON", default)


def project_location():
    project_id = project_store.active_id()
    folder = project_store.read_project(project_id).directory if project_id else project_store.base_dir()
    root = folder / HISTORY_DIR
    if any(path.is_symlink() for path in (root, *root.parents)):
        raise ValueError("保存先にシンボリックリンクがあります。")
    return project_id, root


def safe_artifact(output, relative):
    """Resolve only regular files inside this run, rejecting symlinked paths."""
    root = output.absolute()
    path = root.joinpath(relative)
    try:
        if not path.resolve().is_relative_to(root.resolve()):
            return None
        if any(part.is_symlink() for part in (path, *path.parents)) or not path.is_file():
            return None
        return path
    except (OSError, RuntimeError, ValueError):
        return None


def read_snapshot(folder):
    path = safe_artifact(folder / "results", MANIFEST)
    if path is None:
        return None
    try:
        return TrialRun.from_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def partial_views(folder, snapshot):
    output = folder / "results"
    paths = {}
    if snapshot:
        for artifact in snapshot.artifacts:
            path = safe_artifact(output, artifact.path)
            if path is not None:
                paths[artifact.path] = path
    manifest = safe_artifact(output, MANIFEST)
    if manifest:
        paths[MANIFEST] = manifest
    launch_log = safe_artifact(folder, "launch.log")
    if launch_log:
        paths["Lab起動ログ"] = launch_log
    return paths


def rate(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def seconds(value):
    return "—" if value is None else f"{value:.3f}"


class NumericalTrialTab(QWidget):
    def __init__(self):
        super().__init__()
        self._folder = None
        self._owner = None
        self._cancel = None
        self._snapshot = None
        self._pending = b""
        self._cancel_requested = False

        layout = QVBoxLayout(self)
        config = QFormLayout()
        self.mode = QComboBox()
        self.mode.addItem("かんたん", False)
        self.mode.addItem("詳細・一括", True)
        config.addRow("設定", self.mode)
        self.controller = QComboBox()
        for label, value in (
            ("SDK（担当者用）", "sdk"),
            ("Example（接続確認・落下／着地検知なし）", "example"),
            ("Reference Mission（参考アルゴリズム）", "reference-mission"),
            ("Test Double（評価器検証用）", "test-double"),
            ("C++ヘッダーを指定", "custom"),
            ("保存済みworkerを指定", "worker"),
        ):
            self.controller.addItem(label, value)
        config.addRow("Controller", self.controller)
        self.custom_controller = QLineEdit()
        self.controller_row = self._path_row(
            self.custom_controller, "Controllerを開く",
            lambda: "C++ヘッダー (*.h *.hpp)" if self.controller.currentData() == "custom" else "すべて (*)",
        )
        config.addRow(self.controller_row)
        self.trust = QCheckBox("このファイルを信頼し、ローカルで実行する")
        self.custom_controller.textChanged.connect(lambda: self.trust.setChecked(False))
        config.addRow(self.trust)
        layout.addLayout(config)

        self.scenario = QComboBox()
        self.seed = QLineEdit("27")
        self.seed.setPlaceholderText("例 27")
        simple = QWidget()
        simple_form = QFormLayout(simple)
        simple_form.addRow("シナリオ", self.scenario)
        scenario_hint = QLabel()
        scenario_hint.setWordWrap(True)
        self.scenario.currentTextChanged.connect(lambda name: scenario_hint.setText(SCENARIO_HINTS.get(name, "")))
        simple_form.addRow(scenario_hint)
        simple_form.addRow("Seed", self.seed)
        self.scenarios = QListWidget()
        self.scenarios.setMaximumHeight(114)
        self.scenarios.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.custom_scenario = QLineEdit()
        self.custom_scenario.setPlaceholderText("任意のシナリオ設定（JSON）")
        self.seeds = QLineEdit("27")
        self.seeds.setPlaceholderText("例 27, 43, 81")
        advanced = QWidget()
        advanced_form = QFormLayout(advanced)
        advanced_form.addRow("固定シナリオ（複数選択可）", self.scenarios)
        advanced_form.addRow("個別設定", self._path_row(
            self.custom_scenario, "個別シナリオを開く", lambda: "JSON (*.json)"))
        advanced_form.addRow("Seeds", self.seeds)
        self.config_pages = QStackedWidget()
        self.config_pages.addWidget(simple)
        self.config_pages.addWidget(advanced)
        layout.addWidget(self.config_pages)

        actions = QHBoxLayout()
        self.plot = QCheckBox("時系列PNGを作成")
        self.plot.setChecked(True)
        self.start_button = QPushButton("試験開始")
        self.stop_button = QPushButton("中断")
        actions.addWidget(self.plot)
        actions.addStretch()
        actions.addWidget(self.start_button)
        actions.addWidget(self.stop_button)
        layout.addLayout(actions)
        self.status = QLabel("シナリオ一覧を取得中")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setFormat("%v / %m 試験完了")
        layout.addWidget(self.progress)

        history_row = QHBoxLayout()
        history_row.addWidget(QLabel("試験履歴"))
        self.history = QComboBox()
        history_row.addWidget(self.history, 1)
        open_run = QPushButton("保存先を開く")
        open_run.clicked.connect(self.open_run)
        history_row.addWidget(open_run)
        refresh = QPushButton("更新")
        refresh.clicked.connect(lambda: self.refresh_history())
        history_row.addWidget(refresh)
        layout.addLayout(history_row)
        outputs = QTabWidget()
        self.metrics = QTableWidget(0, 6)
        self.metrics.setHorizontalHeaderLabels(
            ["判定", "検知率", "誤検知率", "未検知率", "遅延 中央値 (s)", "遅延 p95 (s)"])
        self.metrics.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        outputs.addTab(self.metrics, "集計")
        artifact_page = QWidget()
        artifact_layout = QVBoxLayout(artifact_page)
        artifact_row = QHBoxLayout()
        self.artifacts = QComboBox()
        open_artifact = QPushButton("ファイルを開く")
        open_artifact.clicked.connect(self.open_artifact)
        artifact_row.addWidget(self.artifacts, 1)
        artifact_row.addWidget(open_artifact)
        artifact_layout.addLayout(artifact_row)
        self.file_text = QPlainTextEdit()
        self.file_text.setReadOnly(True)
        self.file_image = QLabel()
        self.file_image.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll = QScrollArea()
        scroll.setWidget(self.file_image)
        scroll.setWidgetResizable(True)
        self.preview = QStackedWidget()
        self.preview.addWidget(self.file_text)
        self.preview.addWidget(scroll)
        artifact_layout.addWidget(self.preview)
        outputs.addTab(artifact_page, "PNG・CSV・結果・ログ")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setMaximumBlockCount(200)
        outputs.addTab(self.log, "実行通知")
        layout.addWidget(outputs, 1)

        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.readyReadStandardOutput.connect(self._read_progress)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._process_error)
        self.catalog = QProcess(self)
        self.catalog.finished.connect(self._load_catalog)
        self.catalog.errorOccurred.connect(self._catalog_error)
        self.mode.currentIndexChanged.connect(self.config_pages.setCurrentIndex)
        self.controller.currentIndexChanged.connect(self._refresh_controls)
        self.start_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(self.stop)
        self.history.currentIndexChanged.connect(self._show_history)
        self.artifacts.currentIndexChanged.connect(self._preview_artifact)
        self.refresh_history()
        self._refresh_controls()
        self._catalog_requested = False

    def showEvent(self, event):
        super().showEvent(event)
        if not self._catalog_requested:
            self._catalog_requested = True
            self.catalog.start(numerical_python(), [str(CLI), "--list-scenarios"])

    def _path_row(self, edit, title, file_filter):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(edit)
        browse = QPushButton("参照")
        browse.clicked.connect(lambda: self._browse(edit, title, file_filter()))
        layout.addWidget(browse)
        return row

    def _browse(self, edit, title, file_filter):
        path, _ = QFileDialog.getOpenFileName(self, title, edit.text(), file_filter)
        if path:
            edit.setText(path)

    def _load_catalog(self, code, _status):
        try:
            names = json.loads(bytes(self.catalog.readAllStandardOutput()))
            if code or not isinstance(names, list) or not names or any(
                    not isinstance(name, str) or not name for name in names):
                raise ValueError()
        except ValueError:
            self._catalog_error()
            return
        self.scenario.addItems(names)
        self.scenarios.addItems(names)
        for index, name in enumerate(names):
            hint = SCENARIO_HINTS.get(name, "")
            self.scenario.setItemData(index, hint, Qt.ItemDataRole.ToolTipRole)
            self.scenarios.item(index).setToolTip(hint)
        self.scenarios.item(0).setSelected(True)
        self.status.setText("実行条件を選んでください。")
        self._refresh_controls()

    def _catalog_error(self, *_):
        reason = bytes(self.catalog.readAllStandardError()).decode("utf-8", errors="replace").strip()
        self.status.setText("数値CLIを起動できません。" + (f" {reason}" if reason else ""))

    def active(self):
        return self.process.state() != QProcess.ProcessState.NotRunning

    def _refresh_controls(self, *_):
        active = self.active()
        show_file = self.controller.currentData() in ("custom", "worker")
        self.controller_row.setVisible(show_file)
        self.trust.setVisible(show_file)
        self.start_button.setEnabled(not active and self.scenario.count() > 0)
        self.stop_button.setEnabled(active and not self._cancel_requested)
        for widget in (self.mode, self.controller, self.controller_row, self.trust,
                       self.config_pages, self.plot):
            widget.setEnabled(not active)

    def _arguments(self):
        if self.mode.currentData():
            scenarios = [item.text() for item in self.scenarios.selectedItems()]
            if self.custom_scenario.text().strip():
                scenarios.append(self._input_path(self.custom_scenario.text(), {".json"}))
            tokens = self.seeds.text().replace(",", " ").split()
        else:
            scenarios = [self.scenario.currentText()]
            tokens = [self.seed.text().strip()]
        if not scenarios or not tokens:
            raise ValueError("シナリオとSeedを1件以上指定してください。")
        if any(not token.isascii() or not token.isdecimal() or len(token) > 20 for token in tokens):
            raise ValueError("Seedは0以上、2⁶⁴未満の整数を指定してください。")
        seeds = [int(token) for token in tokens]
        if any(seed >= 2**64 for seed in seeds):
            raise ValueError("Seedは0以上、2⁶⁴未満の整数を指定してください。")
        controller = self.controller.currentData()
        options = ["--controller", controller]
        if controller in ("custom", "worker"):
            if not self.trust.isChecked():
                raise ValueError("信頼できるファイルであることを確認してください。")
            path = self._input_path(self.custom_controller.text(), {".h", ".hpp"} if controller == "custom" else None)
            options = ["--worker" if controller == "worker" else "--controller", path]
        for scenario in scenarios:
            options += ["--scenario", scenario]
        for seed in seeds:
            options += ["--seed", str(seed)]
        if self.plot.isChecked():
            options.append("--plot")
        return options, len(scenarios) * len(seeds)

    @staticmethod
    def _input_path(raw, suffixes):
        path = Path(raw.strip()).expanduser().resolve()
        if not path.is_file() or (suffixes and path.suffix.lower() not in suffixes):
            raise ValueError(f"入力ファイルを確認してください。 {path}")
        return str(path)

    def start(self):
        if self.active() or not self.scenario.count():
            return
        try:
            options, count = self._arguments()
            owner, root = project_location()
            folder = root / uuid4().hex
            folder.mkdir(parents=True)
            mark_run(folder, "numerical", project_id=owner)
            self._cancel = TemporaryDirectory(prefix="cansat-numerical-cancel-")
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        self._folder, self._owner = folder, owner
        self._snapshot = None
        self._pending = b""
        self._cancel_requested = False
        self.log.clear()
        self.progress.setRange(0, count)
        self.progress.setValue(0)
        args = [str(CLI), "--progress-jsonl", "--out", str(folder / "results"),
                "--cancel-file", str(Path(self._cancel.name) / "requested"), *options]
        if owner is not None:
            args += ["--project-id", owner]
        self.process.setStandardErrorFile(str(folder / "launch.log"))
        self.status.setText("数値CLIを起動中")
        self.process.start(numerical_python(), args)
        self._refresh_controls()

    def stop(self):
        if not self.active() or self._cancel_requested or self._cancel is None:
            return
        try:
            (Path(self._cancel.name) / "requested").touch()
        except OSError as error:
            self.status.setText(f"中断を通知できません。 {error}")
            return
        self._cancel_requested = True
        self.status.setText("中断処理中。完了済みの試験を保存しています。")
        self._refresh_controls()

    def _read_progress(self):
        self._pending += bytes(self.process.readAllStandardOutput())
        lines = self._pending.split(b"\n")
        self._pending = lines.pop()
        for line in lines:
            try:
                snapshot = TrialRun.from_json(line.decode("utf-8"))
            except (UnicodeError, ValueError):
                self.log.appendPlainText(line[:1000].decode("utf-8", errors="replace"))
                continue
            if snapshot.project_id != self._owner:
                continue
            self._snapshot = snapshot
            self._display_progress(snapshot)
            self.log.appendPlainText(f"{STATUS[snapshot.state]} {snapshot.finished_trials}/{len(snapshot.inputs)}")

    def _display_progress(self, snapshot):
        self.progress.setRange(0, len(snapshot.inputs))
        self.progress.setValue(snapshot.finished_trials)
        status = STATUS[snapshot.state]
        if self._cancel_requested and snapshot.state in ("running", "preparing"):
            status = "中断処理中。完了済みの試験を保存しています。"
        if snapshot.reason:
            status += f"  {snapshot.reason}"
        self.status.setText(status)

    def _cleanup_cancel(self):
        if self._cancel is not None:
            self._cancel.cleanup()
            self._cancel = None

    def _finished(self, code, _status):
        self._read_progress()
        self._cleanup_cancel()
        snapshot = self._snapshot or read_snapshot(self._folder)
        if snapshot and snapshot.state in ("completed", "cancelled", "failed"):
            self._display_progress(snapshot)
        else:
            self.status.setText(f"実行が途中で終了しました。終了コード {code}。起動ログを確認してください。")
        self.refresh_history(self._folder)
        self._refresh_controls()

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            message = self.process.errorString()
            self.status.setText(f"起動できません。 {message}")
            (self._folder / "launch.log").write_text(message, encoding="utf-8")
            self._cleanup_cancel()
            self.refresh_history(self._folder)
            self._refresh_controls()

    def refresh_history(self, preferred=None):
        preferred = preferred or self.history.currentData()
        self.history.blockSignals(True)
        self.history.clear()
        try:
            owner, root = project_location()
            candidates = sorted(root.iterdir(), key=lambda folder: folder.stat().st_mtime, reverse=True) if root.is_dir() else []
            for folder in candidates:
                if folder.is_symlink() or not folder.is_dir():
                    continue
                try:
                    manifest = folder / PROJECT_MANIFEST
                    if run_owner(folder) != owner or not manifest.is_file():
                        continue
                    snapshot = read_snapshot(folder)
                    if snapshot is not None and snapshot.project_id != owner:
                        continue
                    state = STATUS[snapshot.state] if snapshot else "記録なし・起動ログ"
                    when = manifest.read_text(encoding="utf-8")
                    started = json.loads(when)["started_at"][:19].replace("T", " ")
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                self.history.addItem(f"{started} UTC  {state}  {folder.name[:8]}", folder)
        except (OSError, ValueError) as error:
            if not self.active() and self.status.text() == "シナリオ一覧を取得中":
                self.log.appendPlainText(str(error))
        self.history.blockSignals(False)
        index = self.history.findData(preferred)
        if index >= 0:
            self.history.setCurrentIndex(index)
        self._show_history()

    def _show_history(self, *_):
        folder = self.history.currentData()
        self.artifacts.clear()
        self.metrics.setRowCount(0)
        if folder is None:
            self._preview_artifact()
            return
        snapshot = read_snapshot(folder)
        paths = partial_views(folder, snapshot)
        for name, path in paths.items():
            self.artifacts.addItem(name, path)
        for name in ("summary.json", "result.json"):
            if name in paths:
                try:
                    self._show_metrics(json.loads(paths[name].read_text(encoding="utf-8")), name == "result.json")
                except (OSError, ValueError, KeyError, TypeError) as error:
                    self.log.appendPlainText(str(error))
                break

    def _show_metrics(self, data, single):
        items = data["evaluation"]
        headers = (
            ["判定", "検知", "誤検知", "未検知", "初回時刻 (s)", "遅延 (s)"] if single
            else ["判定", "検知率", "誤検知率", "未検知率", "遅延 中央値 (s)", "遅延 p95 (s)"]
        )
        self.metrics.setHorizontalHeaderLabels(headers)
        self.metrics.setRowCount(len(items))
        for row, (name, value) in enumerate(items.items()):
            if single:
                detected = "検知" if value["delay_s"] is not None else "—"
                false = "あり" if value["false_positive_s"] else "なし"
                miss = "未検知" if value["missed"] else "—"
                latency = seconds(value["delay_s"])
                columns = [EVENT_NAMES.get(name, name), detected, false, miss, seconds(value.get("first_s")), latency]
            else:
                columns = [EVENT_NAMES.get(name, name), rate(value["detection_rate"]),
                           rate(value["false_positive_trial_rate"]), rate(value["miss_rate"]),
                           seconds(value["delay_median_s"]), seconds(value["delay_p95_s"])]
            for column, text in enumerate(columns):
                self.metrics.setItem(row, column, QTableWidgetItem(text))
        self.metrics.resizeColumnsToContents()

    def _preview_artifact(self, *_):
        path = self.artifacts.currentData()
        self.file_image.clear()
        self.file_text.clear()
        self.preview.setCurrentIndex(0)
        if path is None:
            return
        if path.suffix == ".png":
            self.preview.setCurrentIndex(1)
            self.file_image.setPixmap(QPixmap(str(path)))
            return
        if path.suffix not in (".csv", ".json", ".log", ".txt"):
            return
        try:
            with path.open("rb") as handle:
                raw = handle.read(PREVIEW_BYTES + 1)
            text = raw[:PREVIEW_BYTES].decode("utf-8", errors="replace")
            if len(raw) > PREVIEW_BYTES:
                text += "\n\n… 続きは「ファイルを開く」で確認できます。"
            self.file_text.setPlainText(text)
        except OSError as error:
            self.file_text.setPlainText(str(error))

    def open_artifact(self):
        path = self.artifacts.currentData()
        if path is not None and path.suffix in (".png", ".csv", ".json", ".log", ".txt"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_run(self):
        if folder := self.history.currentData():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
