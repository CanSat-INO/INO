"""Lab controls for the hybrid Gazebo runner and its project-owned evidence."""

import sys
import time
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QProcess, QUrl, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QCheckBox, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

import project_store
from simulation_runs import mark_run, run_owner
from trial_contract import MANIFEST, Artifact, TrialRun

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tools/hybrid_trials/run_gui.py"
STATES = {"preparing": "準備中", "running": "実行中", "completed": "完了",
          "cancelled": "中断", "failed": "失敗"}
PREVIEW_BYTES = 128 * 1024
PHASES = {"ground_wait": "電源投入・地上待機", "ascent": "クレーン上昇",
          "ascent_pause": "上昇一時停止", "aloft_wait": "上空待機",
          "post_contact": "着地・振動収束待ち", "rest": "着地後静止", "ground": "Gazebo 地上フェーズ"}


def history_root():
    return project_store.data_dir() / "hybrid-runs"


def read_tail(path):
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - PREVIEW_BYTES))
        return stream.read(PREVIEW_BYTES).decode("utf-8", errors="replace")


def owned_artifact(folder, relative):
    checked = Artifact("preview", relative)
    target = folder / checked.path
    resolved = target.resolve()
    if folder.is_symlink() or not resolved.is_relative_to(folder.resolve()) or not resolved.is_file():
        raise ValueError("成果物が見つからないか、実行フォルダ外を参照しています。")
    return resolved


class HybridTrialTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.viewer_stopping = False
        self.viewer = QProcess(self)
        self.viewer.started.connect(self._stop_replay_if_requested)
        self.viewer.finished.connect(self.replay_finished)
        self.viewer.errorOccurred.connect(self.replay_error)
        self.viewer.readyReadStandardError.connect(self.replay_log)
        self.viewer.readyReadStandardOutput.connect(self.replay_log)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_progress)
        self.process.readyReadStandardError.connect(self.read_log)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.pending = b""
        self.run_folder = None
        self.owner = None
        self.stopping = False
        self.last_snapshot = None
        self.started_at = None

        layout = QVBoxLayout(self)
        note = QLabel('試作版: 標準フィールド。MainはReference／SDK、Drive・CameraはMock／External。実測校正なし。基準の0.5m・無風・東0.25m以外は未検証です。')
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.field = self.combo(form, "フィールド", (("標準Gazebo", "standard"),))
        self.phase = self.combo(form, "開始フェーズ", (("電源投入から", "power-on"),))
        self.release = self.combo(form, "放出方式", (("INØ クレーン", "crane"),))
        self.controller = self.combo(form, "Main Controller",
                                     (("Reference Main（参考ミッション）", "reference"),
                                      ("SDK Main（担当CPP）", "sdk")))
        self.roles = {}
        for role in ('drive', 'camera'):
            self.roles[role] = self.combo(form, role.title(), (('Mock', 'mock'), ('External（担当CPP）', 'external')))
        self.height = self.number(form, "放出高度 (m)", .5, .1, 200)
        self.east = self.number(form, "東向き風速 (m/s)", 0, -30, 30)
        self.north = self.number(form, "北向き風速 (m/s)", 0, -30, 30)
        self.lift = self.number(form, "クレーン上昇時間 (s)", 3, .1, 120)
        self.goal_east = self.number(form, "ゴール東 (m)・直進のみ", .25, .13, 2)
        self.goal_north = self.number(form, "ゴール北 (m)・未対応", 0, 0, 0)
        self.seed = QLineEdit("27")
        form.addRow("Seed", self.seed)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.start_button = QPushButton("実行")
        self.start_button.clicked.connect(self.start)
        self.stop_button = QPushButton("停止")
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.setEnabled(False)
        refresh = QPushButton("履歴を更新")
        refresh.clicked.connect(self.refresh)
        for button in (self.start_button, self.stop_button, refresh):
            buttons.addWidget(button)
        self.live_view = QCheckBox("Gazebo を表示")
        self.live_view.setChecked(True)
        buttons.insertWidget(1, self.live_view)
        layout.insertLayout(1, buttons)
        self.telemetry = QLabel()
        self.telemetry.setWordWrap(True)
        layout.insertWidget(2, self.telemetry)
        self.status = QLabel("試験条件を選択してください。")
        self.status.setWordWrap(True)
        layout.insertWidget(3, self.status)
        self.history = QComboBox()
        self.history.currentIndexChanged.connect(self.show_artifacts)
        self.artifacts = QComboBox()
        self.artifacts.currentIndexChanged.connect(self.preview)
        layout.addWidget(self.history)
        layout.addWidget(self.artifacts)
        open_button = QPushButton("成果物を開く")
        open_button.clicked.connect(self.open_artifact)
        layout.addWidget(open_button)
        self.replay_button = QPushButton("Gazebo で数値飛行を再生")
        self.replay_button.setEnabled(False)
        self.replay_button.clicked.connect(self.replay_air)
        layout.addWidget(self.replay_button)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setMaximumHeight(105)
        layout.addWidget(self.log)
        self.phase_timer = QTimer(self)
        self.phase_timer.setInterval(1000)
        self.phase_timer.timeout.connect(self.update_phase)
        self.refresh()

    def update_phase(self):
        if not self.active() or self.run_folder is None:
            return
        try:
            import json
            path = self.run_folder / "mission-truth.jsonl"
            data = read_tail(path) if path.is_file() else ""
            lines = data.split("\n")[:-1]
            row = next((json.loads(line) for line in reversed(lines) if line.startswith("{")), None)
            elapsed = time.monotonic() - self.started_at
            if row is None:
                self.telemetry.setText(f"Gazebo 時計・地上センサーを待機中 · 実時間 {elapsed:.1f} 秒")
            else:
                position = row.get("position_enu_m")
                coordinates = " / ".join(f"{value:.2f}" for value in position) if position else "未取得"
                main = row.get("main_state")
                main_label = "未受信" if main is None else str(main)
                motion = ""
                if "speed_mps" in row:
                    motion = f" · {row['speed_mps']:.2f} m/s"
                if "yaw_deg" in row:
                    motion += f" · 方位 {row['yaw_deg']:.1f}°"
                if "goal_distance_m" in row:
                    motion += f" · ゴールまで {row['goal_distance_m']:.2f} m"
                phase = PHASES.get(row["phase"], row["phase"])
                camera = row.get("camera_state", "未取得")
                capture_id = row.get("capture_id", row.get("capture_count", "未取得"))
                self.telemetry.setText(
                    f"{phase} · 仮想時間 {row['mission_elapsed_s']:.2f} 秒 · 実時間 {elapsed:.1f} 秒\n"
                    f"位置 E/N/U {coordinates} m · 機構 {row['mechanism']}{motion}\n"
                    f"Main 状態 {main_label} · Camera {camera} · 撮影 ID {capture_id}"
                )
        except (OSError, ValueError):
            pass
        try:
            sources = [self.run_folder.parent / "hybrid-launch.log"]
            sources.extend(self.run_folder / name for name in ("gazebo.log", "bench.log", "resident.log", "build.log"))
            sections = []
            for log in sources:
                if log.is_file():
                    lines = read_tail(log).splitlines()
                    if lines:
                        sections.append(f"[{log.name}]\n" + "\n".join(lines[-12:]))
            current = "\n\n".join(sections)
            if current and current != self.log.toPlainText():
                self.log.setPlainText(current)
        except OSError:
            pass

    @staticmethod
    def combo(form, title, options):
        widget = QComboBox()
        for label, key in options:
            widget.addItem(label, key)
        form.addRow(title, widget)
        return widget

    @staticmethod
    def number(form, title, default, minimum, maximum):
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setValue(default)
        form.addRow(title, widget)
        return widget

    def active(self):
        return any(proc.state() != QProcess.ProcessState.NotRunning
                   for proc in (self.process, self.viewer))

    def options(self):
        controller = self.controller.currentData()
        seed = int(self.seed.text())
        if not 0 <= seed < 2**64:
            raise ValueError("Seedは符号なし64ビット整数です。")
        return {"field": self.field.currentData(), "start-phase": self.phase.currentData(),
                "controller": controller, "main": "external", **{key: widget.currentData() for key, widget in self.roles.items()},
                "height-m": self.height.value(), "wind-east-mps": self.east.value(),
                "wind-north-mps": self.north.value(), "lift-duration-s": self.lift.value(), "seed": seed,
                "goal-east-m": self.goal_east.value(), "goal-north-m": self.goal_north.value()}

    def start(self):
        if self.active():
            return
        try:
            options = self.options()
            if not RUNNER.is_file():
                raise ValueError("Gazebo統合ランナーが見つかりません。")
            self.owner = project_store.active_id()
            folder = history_root() / uuid4().hex
            mark_run(folder, "hybrid", project_id=self.owner)
            self.run_folder = folder / "mission"
        except (ValueError, OSError) as error:
            self.status.setText(str(error))
            return
        arguments = [str(RUNNER), "--out", str(self.run_folder), "--progress-jsonl"]
        if not self.live_view.isChecked():
            arguments.append("--headless")
        if self.owner is not None:
            arguments.extend(("--project-id", self.owner))
        for key, value in options.items():
            arguments.extend((f"--{key}", str(value)))
        self.pending = b""
        self.stopping = False
        self.last_snapshot = None
        self.log.clear()
        self.details.clear()
        self.start_button.setEnabled(False)
        self.replay_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.started_at = time.monotonic()
        self.telemetry.clear()
        self.live_view.setEnabled(False)
        self.status.setText(f"準備中 · 保存先 {self.run_folder}")
        self.process.setWorkingDirectory(str(ROOT))
        self.process.start(sys.executable, arguments)
        self.phase_timer.start()

    def stop(self):
        viewer_state = self.viewer.state()
        if viewer_state != QProcess.ProcessState.NotRunning:
            if not self.viewer_stopping:
                self.viewer_stopping = True
                self.status.setText("数値飛行の再生を停止中")
                self.stop_button.setEnabled(False)
                if viewer_state == QProcess.ProcessState.Running:
                    self._stop_replay_if_requested()
            return
        if self.active() and not self.stopping:
            self.stopping = True
            self.status.setText("停止処理中")
            self.stop_button.setEnabled(False)
            self.process.terminate()

    def _stop_replay_if_requested(self):
        if self.viewer_stopping:
            self.viewer.terminate()

    def read_progress(self):
        self.pending += bytes(self.process.readAllStandardOutput())
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            try:
                snapshot = TrialRun.from_json(line.decode("utf-8"))
            except (ValueError, UnicodeError):
                self.log.appendPlainText(line.decode("utf-8", errors="replace"))
                continue
            if snapshot.project_id == self.owner:
                self.last_snapshot = snapshot
                self.show_status(snapshot)
        if len(self.pending) > 2 * 1024 * 1024:
            self.pending = b""

    def show_status(self, snapshot):
        status = f"{STATES[snapshot.state]} · 完了 {snapshot.finished_trials}/{len(snapshot.inputs)}"
        if snapshot.reason:
            status += f" · {snapshot.reason}"
        self.status.setText(status)

    def read_log(self):
        data = bytes(self.process.readAllStandardError())
        if data:
            self.log.appendPlainText(data.decode("utf-8", errors="replace"))

    def finished(self, code, _exit_status):
        self.phase_timer.stop()
        self.live_view.setEnabled(True)
        self.read_progress()
        self.read_log()
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        if self.last_snapshot is not None and self.last_snapshot.state in ("completed", "failed", "cancelled"):
            self.show_status(self.last_snapshot)
        else:
            self.status.setText(f"実行記録が確定せず終了しました (終了コード {code})。")
        self.refresh()

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.finished(-1, None)
            self.status.setText(self.process.errorString())

    def refresh(self):
        selected = self.history.currentData()
        self.history.clear()
        try:
            owner = project_store.active_id()
            for folder in sorted(history_root().glob("*"), key=lambda path: path.stat().st_mtime, reverse=True):
                try:
                    if not folder.is_symlink() and run_owner(folder) == owner:
                        if (folder / "mission").is_dir():
                            self.history.addItem(folder.name, folder / "mission")
                except (ValueError, OSError, KeyError):
                    continue
        except (ValueError, OSError) as error:
            self.log.appendPlainText(str(error))
        target = self.run_folder if self.run_folder is not None and not self.active() else selected
        index = self.history.findData(target)
        if index >= 0:
            self.history.setCurrentIndex(index)
        self.show_artifacts()

    def show_artifacts(self):
        self.artifacts.clear()
        self.replay_button.setEnabled(False)
        folder = self.history.currentData()
        if folder is None:
            self.details.clear()
            return
        try:
            path = owned_artifact(folder, MANIFEST)
            snapshot = TrialRun.from_json(path.read_text(encoding="utf-8"))
            if snapshot.project_id != project_store.active_id():
                raise ValueError("実行記録が現在のプロジェクトと一致しません。")
            self.artifacts.addItem("実行条件・状態", MANIFEST)
            if any(artifact.path == "mission-truth.jsonl" for artifact in snapshot.artifacts):
                self.replay_button.setEnabled(sys.platform == "linux" and not self.active())
            for artifact in snapshot.artifacts:
                if artifact.path != MANIFEST:
                    self.artifacts.addItem(f"{artifact.kind} · {artifact.path}", artifact.path)
        except (OSError, ValueError) as error:
            self.details.setPlainText(str(error))

    def replay_air(self):
        if self.active() or self.history.currentData() is None:
            return
        folder = self.history.currentData()
        try:
            if run_owner(folder.parent) != project_store.active_id():
                raise ValueError("選択した実行は現在のプロジェクトに属していません。")
            path = owned_artifact(folder, "mission-truth.jsonl")
        except (OSError, ValueError, KeyError) as error:
            self.status.setText(str(error))
            return
        self.log.clear()
        self.status.setText("数値飛行を別の Gazebo ワールドで再生中")
        self.start_button.setEnabled(False)
        self.replay_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.viewer_stopping = False
        self.viewer.start("/bin/bash", [str(ROOT / "tools/hybrid_trials/replay_air.sh"), str(path)])

    def replay_log(self):
        for output in (self.viewer.readAllStandardOutput(), self.viewer.readAllStandardError()):
            if output:
                self.log.appendPlainText(bytes(output).decode("utf-8", errors="replace").rstrip())

    def replay_finished(self, code, _status):
        self.viewer_stopping = False
        self.replay_log()
        self.status.setText("数値飛行の再生を終了しました。" if code == 0 else "数値飛行の再生に失敗しました。ログを確認してください。")
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.show_artifacts()

    def replay_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.replay_finished(-1, None)

    def artifact_file(self):
        folder = self.history.currentData()
        relative = self.artifacts.currentData()
        if folder is None or relative is None:
            return None
        if run_owner(folder.parent) != project_store.active_id():
            raise ValueError("選択した実行は現在のプロジェクトに属していません。")
        return owned_artifact(folder, relative)

    def preview(self):
        try:
            path = self.artifact_file()
            if path is None:
                return
            if path.suffix.lower() in {".txt", ".json", ".jsonl", ".csv", ".log", ".yaml"}:
                self.details.setPlainText(read_tail(path))
            else:
                self.details.setPlainText(f"{path.name}\n「成果物を開く」で表示します。")
        except (OSError, ValueError, KeyError) as error:
            self.details.setPlainText(str(error))

    def open_artifact(self):
        try:
            path = self.artifact_file()
            if path is not None:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except (OSError, ValueError, KeyError) as error:
            self.details.setPlainText(str(error))
