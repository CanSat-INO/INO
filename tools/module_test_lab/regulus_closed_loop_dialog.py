"""REGULUS 2D閉ループ走行の専用GUI。"""

import sys
import uuid
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class RegulusClosedLoopDialog(QDialog):
    """実C++閉ループ試験とSVG結果表示。"""

    def __init__(self, project, parent=None):
        super().__init__(parent)

        self.project = Path(project).expanduser().resolve()
        self.phase = None
        self.cancelled = False
        self.simulation_passed = None
        self.csv_path = None
        self.plots_path = None
        self.settings_path = None
        self.result_path = None
        self.result_recorded = False

        self.setWindowTitle(
            "REGULUS 2D閉ループ走行シミュレーション"
        )
        self.resize(1100, 920)

        layout = QVBoxLayout(self)

        title = QLabel(
            "REGULUS 2D閉ループ走行シミュレーション"
        )
        title.setStyleSheet(
            "font-size: 19px; font-weight: bold;"
        )
        layout.addWidget(title)

        info = QLabel(
            "走行条件を設定して、REGULUSの実C++制御ロジックを"
            "2D空間で検証します。\n"
            "ゴール判定半径: 5 m / GNSS・磁気センサー: 有効 / "
            "バッテリー: 4.0 V（固定）"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        def number(minimum, maximum, value, decimals, step):
            spin = QDoubleSpinBox()
            spin.setDecimals(decimals)
            spin.setRange(minimum, maximum)
            spin.setSingleStep(step)
            spin.setValue(value)
            return spin

        self.conditions_group = QGroupBox("走行条件")
        conditions_layout = QHBoxLayout(self.conditions_group)

        left = QWidget()
        left_form = QFormLayout(left)

        right = QWidget()
        right_form = QFormLayout(right)

        self.goal_lat_spin = number(
            -88.999999, 88.999999, 35.0, 8, 0.0001
        )
        self.goal_lon_spin = number(
            -180.0, 180.0, 139.001, 8, 0.0001
        )
        self.distance_spin = number(
            0.0, 10000.0, 30.0, 2, 1.0
        )
        self.heading_spin = number(
            0.0, 360.0, 0.0, 1, 5.0
        )

        left_form.addRow("ゴール緯度 (°)", self.goal_lat_spin)
        left_form.addRow("ゴール経度 (°)", self.goal_lon_spin)
        left_form.addRow("開始距離・西側 (m)", self.distance_spin)
        left_form.addRow("初期方位 (°)", self.heading_spin)

        self.manual_start_check = QCheckBox(
            "開始緯度・経度を直接指定する"
        )
        left_form.addRow(self.manual_start_check)

        self.start_lat_spin = number(
            -88.999999, 88.999999, 35.0, 8, 0.0001
        )
        self.start_lon_spin = number(
            -180.0, 180.0, 139.0, 8, 0.0001
        )

        self.start_lat_spin.setEnabled(False)
        self.start_lon_spin.setEnabled(False)

        self.manual_start_check.toggled.connect(
            self.start_lat_spin.setEnabled
        )
        self.manual_start_check.toggled.connect(
            self.start_lon_spin.setEnabled
        )

        self.speed_spin = number(
            0.01, 10.0, 0.4, 2, 0.05
        )
        self.turn_spin = number(
            0.1, 720.0, 60.0, 1, 5.0
        )

        self.dt_spin = QSpinBox()
        self.dt_spin.setRange(10, 1000)
        self.dt_spin.setValue(50)
        self.dt_spin.setSuffix(" ms")

        self.time_spin = number(
            0.1, 3600.0, 150.0, 1, 10.0
        )

        right_form.addRow("開始緯度 (°)", self.start_lat_spin)
        right_form.addRow("開始経度 (°)", self.start_lon_spin)
        right_form.addRow("前進速度 (m/s)", self.speed_spin)
        right_form.addRow("旋回速度 (°/s)", self.turn_spin)
        right_form.addRow("制御周期", self.dt_spin)
        right_form.addRow("最大時間 (s)", self.time_spin)

        conditions_layout.addWidget(left, 1)
        conditions_layout.addWidget(right, 1)
        layout.addWidget(self.conditions_group)

        note = QLabel(
            "開始緯度・経度を直接指定した場合は、"
            "「開始距離・西側」の設定を使用しません。"
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.conditions_note = note

        self.conditions_toggle = QPushButton(
            "走行条件を隠す"
        )
        self.conditions_toggle.clicked.connect(
            self.toggle_conditions
        )
        layout.addWidget(self.conditions_toggle)

        project_label = QLabel(
            "対象プロジェクト: " + str(self.project)
        )
        project_label.setWordWrap(True)
        layout.addWidget(project_label)

        warning = QLabel(
            "注意：信頼したC++コードをPC上でコンパイル・"
            "ネイティブ実行します。完全な隔離環境ではありません。\n"
            "実機への接続・書き込みは行いません。"
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        self.consent = QCheckBox(
            "上記のC++コードをPCで実行することに同意します"
        )
        layout.addWidget(self.consent)

        row = QHBoxLayout()

        self.run_button = QPushButton(
            "2D閉ループ走行試験を実行"
        )
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self.start_test)
        row.addWidget(self.run_button)

        self.stop_button = QPushButton("試験を中止")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_test)
        row.addWidget(self.stop_button)

        layout.addLayout(row)

        self.status = QLabel("未実行")
        layout.addWidget(self.status)

        self.tabs = QTabWidget()
        self.svg_widgets = {}

        for key, label in (
            ("trajectory", "2D走行軌跡"),
            ("distance", "ゴール距離"),
            ("heading", "機体方位・モーター"),
        ):
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)

            view = QSvgWidget()
            view.setMinimumHeight(260)

            tab_layout.addWidget(view)

            self.svg_widgets[key] = view
            self.tabs.addTab(tab, label)

        self.tabs.setEnabled(False)
        layout.addWidget(self.tabs, stretch=1)

        self.enlarge_button = QPushButton(
            "選択中のグラフを拡大表示…"
        )
        self.enlarge_button.setEnabled(False)
        self.enlarge_button.clicked.connect(
            self.show_large_graph
        )
        layout.addWidget(self.enlarge_button)

        self.history_button = QPushButton(
            "保存済み実験履歴を開く…"
        )
        self.history_button.clicked.connect(
            self.open_history_dialog
        )
        layout.addWidget(self.history_button)

        layout.addWidget(QLabel("実行ログ"))

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(170)
        layout.addWidget(self.output)

        self.process = QProcess(self)

        self.process.readyReadStandardOutput.connect(
            self.read_stdout
        )
        self.process.readyReadStandardError.connect(
            self.read_stderr
        )
        self.process.finished.connect(
            self.process_finished
        )
        self.process.errorOccurred.connect(
            self.process_error
        )

        self.consent.toggled.connect(
            self.update_buttons
        )

    def open_history_dialog(self):
        if (
            self.process.state()
            != QProcess.ProcessState.NotRunning
        ):
            return

        from regulus_run_history_dialog import (
            RegulusRunHistoryDialog,
        )

        folder = (
            Path(__file__).resolve().parent
            / "closed_loop_runs"
        )

        dialog = RegulusRunHistoryDialog(
            folder,
            self,
        )
        dialog.exec()

    def set_conditions_expanded(self, expanded):
        self.conditions_group.setVisible(expanded)
        self.conditions_note.setVisible(expanded)

        self.conditions_toggle.setText(
            "走行条件を隠す"
            if expanded
            else "走行条件を表示する"
        )

    def toggle_conditions(self, _checked=False):
        self.set_conditions_expanded(
            self.conditions_group.isHidden()
        )

    def show_large_graph(self):
        if not self.tabs.isEnabled():
            return

        if self.plots_path is None:
            return

        names = ("trajectory", "distance", "heading")
        index = self.tabs.currentIndex()

        if not 0 <= index < len(names):
            return

        path = (
            Path(self.plots_path)
            / f"{names[index]}.svg"
        )

        if not path.is_file():
            QMessageBox.warning(
                self,
                "グラフが見つかりません",
                str(path),
            )
            return

        preview = QDialog(self)
        preview.setWindowTitle(
            "グラフ拡大表示 - "
            + self.tabs.tabText(index)
        )
        preview.resize(1120, 760)
        preview.setSizeGripEnabled(True)

        preview_layout = QVBoxLayout(preview)

        view = QSvgWidget(preview)
        view.load(str(path))

        if not view.renderer().isValid():
            QMessageBox.warning(
                self,
                "SVGの読み込みエラー",
                str(path),
            )
            return

        view.renderer().setAspectRatioMode(
            Qt.AspectRatioMode.KeepAspectRatio
        )
        preview_layout.addWidget(view)

        preview.exec()

    def update_buttons(self, *_):
        running = (
            self.process.state()
            != QProcess.ProcessState.NotRunning
        )
        self.run_button.setEnabled(
            self.consent.isChecked() and not running
        )
        self.stop_button.setEnabled(running)
        self.conditions_group.setEnabled(not running)
        self.history_button.setEnabled(not running)

    def start_test(self):
        if (
            not self.consent.isChecked()
            or self.process.state()
            != QProcess.ProcessState.NotRunning
        ):
            return

        expected = (
            Path.home()
            / "INO-module-lab/reference/regulus"
        ).resolve()

        if self.project != expected:
            QMessageBox.warning(
                self,
                "未対応",
                "現在は既知のREGULUS参考実装のみ対応します。",
            )
            return

        scripts = (
            "regulus_closed_loop.py",
            "regulus_closed_loop_plot.py",
        )

        for name in scripts:
            if not Path(__file__).with_name(name).is_file():
                QMessageBox.warning(
                    self,
                    "実行できません",
                    f"{name} が見つかりません。",
                )
                return

        runs = (
            Path(__file__).resolve().parent
            / "closed_loop_runs"
        )

        if runs.is_symlink():
            QMessageBox.warning(
                self, "出力先エラー",
                "出力フォルダがシンボリックリンクです。",
            )
            return

        try:
            runs.mkdir(exist_ok=True)

            if runs.resolve().is_relative_to(self.project):
                raise ValueError(
                    "参照元REGULUS内には出力できません"
                )

        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self, "出力先エラー", str(exc)
            )
            return

        run_id = "run_" + uuid.uuid4().hex

        self.csv_path = runs / f"{run_id}.csv"
        self.plots_path = runs / f"{run_id}_plots"
        self.settings_path = runs / f"{run_id}_settings.json"
        self.result_path = runs / f"{run_id}_result.json"

        self.cancelled = False
        self.simulation_passed = None
        self.result_recorded = False
        self.tabs.setEnabled(False)
        self.enlarge_button.setEnabled(False)
        self.output.clear()
        self.output.appendPlainText(
            "走行履歴: " + str(self.csv_path)
        )

        self.status.setText(
            "REGULUS実C++の閉ループ走行試験を実行中"
        )

        script = Path(__file__).with_name(
            "regulus_closed_loop.py"
        )

        args = [
            str(script),
            str(self.project),
            "--trust-cpp",
            "--csv-output",
            str(self.csv_path),
            "--goal-lat",
            f"{self.goal_lat_spin.value():.8f}",
            "--goal-lon",
            f"{self.goal_lon_spin.value():.8f}",
            "--initial-distance-m",
            str(self.distance_spin.value()),
            "--initial-heading-deg",
            str(self.heading_spin.value()),
            "--forward-speed-m-s",
            str(self.speed_spin.value()),
            "--turn-rate-deg-s",
            str(self.turn_spin.value()),
            "--dt-ms",
            str(self.dt_spin.value()),
            "--max-time-s",
            str(self.time_spin.value()),
        ]

        if self.manual_start_check.isChecked():
            args.extend([
                "--start-lat",
                f"{self.start_lat_spin.value():.8f}",
                "--start-lon",
                f"{self.start_lon_spin.value():.8f}",
            ])

        self.output.appendPlainText(
            "走行条件: " + " ".join(args[5:])
        )

        from regulus_run_metadata import write_settings

        manual = self.manual_start_check.isChecked()

        settings = {
            "goal_lat": self.goal_lat_spin.value(),
            "goal_lon": self.goal_lon_spin.value(),
            "start_mode": (
                "coordinates" if manual else "west_offset"
            ),
            "start_lat": (
                self.start_lat_spin.value() if manual else None
            ),
            "start_lon": (
                self.start_lon_spin.value() if manual else None
            ),
            "initial_distance_m": self.distance_spin.value(),
            "initial_heading_deg": self.heading_spin.value(),
            "forward_speed_m_s": self.speed_spin.value(),
            "turn_rate_deg_s": self.turn_spin.value(),
            "dt_ms": self.dt_spin.value(),
            "max_time_s": self.time_spin.value(),
            "goal_radius_m": 5.0,
            "gnss_valid": True,
            "mag_valid": True,
            "battery_voltage_v": 4.0,
        }

        try:
            write_settings(
                self.settings_path,
                self.project,
                settings,
            )
        except (OSError, ValueError, TypeError) as exc:
            self.status.setText(
                "試験条件JSONの保存に失敗しました"
            )
            self.output.appendPlainText(str(exc))
            self.update_buttons()
            return

        self.output.appendPlainText(
            "設定JSON: " + str(self.settings_path)
        )

        self.start_process("simulation", args)

    def record_result_metadata(self, status, detail=None):
        if self.result_path is None:
            return True

        if self.result_recorded:
            return True

        from regulus_run_metadata import write_result

        try:
            write_result(
                self.result_path,
                status=status,
                csv_path=self.csv_path,
                plots_path=self.plots_path,
                detail=detail,
            )
        except (OSError, ValueError, TypeError) as exc:
            self.output.appendPlainText(
                "結果JSON保存エラー: " + str(exc)
            )
            return False

        self.result_recorded = True
        self.output.appendPlainText(
            "結果JSON: " + str(self.result_path)
        )
        return True

    def start_process(self, phase, args):
        self.phase = phase

        # -u でPython標準出力をリアルタイムに取得
        self.process.start(
            sys.executable,
            ["-B", "-u", *args],
        )

        self.update_buttons()

    def read_stdout(self):
        chunk = bytes(
            self.process.readAllStandardOutput()
        ).decode("utf-8", errors="replace")

        if chunk:
            self.output.insertPlainText(chunk)
            self.output.ensureCursorVisible()

    def read_stderr(self):
        chunk = bytes(
            self.process.readAllStandardError()
        ).decode("utf-8", errors="replace")

        if chunk:
            self.output.insertPlainText(chunk)
            self.output.ensureCursorVisible()

    def process_finished(self, code, exit_status):
        self.read_stdout()
        self.read_stderr()

        if self.cancelled:
            self.record_result_metadata(
                "CANCELLED",
                f"Cancelled during {self.phase}",
            )
            self.status.setText("試験を中止しました")
            self.update_buttons()
            return

        incomplete_with_csv = (
            self.phase == "simulation"
            and code == 1
            and exit_status
            == QProcess.ExitStatus.NormalExit
            and self.csv_path is not None
            and self.csv_path.is_file()
        )

        if (
            exit_status
            != QProcess.ExitStatus.NormalExit
            or (code != 0 and not incomplete_with_csv)
        ):
            self.record_result_metadata(
                "ERROR",
                f"{self.phase}: exit code {code}",
            )
            self.status.setText(
                f"実行失敗：{self.phase} / 終了コード {code}"
            )
            self.update_buttons()
            return

        if self.phase == "simulation":
            self.simulation_passed = (code == 0)
            if not self.csv_path.is_file():
                self.record_result_metadata(
                    "ERROR",
                    "Simulation completed without CSV",
                )
                self.status.setText(
                    "失敗：走行履歴CSVが見つかりません"
                )
                self.update_buttons()
                return

            self.status.setText(
                "走行完了・グラフを生成中"
            )

            script = Path(__file__).with_name(
                "regulus_closed_loop_plot.py"
            )

            self.start_process(
                "plot",
                [
                    str(script),
                    "--csv",
                    str(self.csv_path),
                    "--output",
                    str(self.plots_path),
                ],
            )
            return

        if self.phase == "plot":
            try:
                for name, widget in self.svg_widgets.items():
                    svg = self.plots_path / f"{name}.svg"

                    if not svg.is_file():
                        raise FileNotFoundError(svg)

                    widget.load(str(svg))

                    if not widget.renderer().isValid():
                        raise ValueError(
                            f"SVGを読み込めません: {svg}"
                        )

                    # SVGの縦横比を保持して表示する
                    widget.renderer().setAspectRatioMode(
                        Qt.AspectRatioMode.KeepAspectRatio
                    )
                    widget.update()

            except (OSError, ValueError) as exc:
                self.record_result_metadata(
                    "ERROR",
                    "SVG loading failed: " + str(exc),
                )
                self.status.setText(
                    "グラフの読み込みに失敗しました"
                )
                self.output.appendPlainText(str(exc))
                self.update_buttons()
                return

            self.tabs.setEnabled(True)
            self.enlarge_button.setEnabled(True)
            self.set_conditions_expanded(False)

            if self.simulation_passed is not None:
                result_status = (
                    "PASS"
                    if self.simulation_passed
                    else "NOT_REACHED"
                )

                if not self.record_result_metadata(
                    result_status,
                    "Simulation and plotting completed",
                ):
                    self.status.setText(
                        "グラフ生成完了・結果JSON保存エラー"
                    )
                    self.update_buttons()
                    return

            if self.simulation_passed is False:
                self.status.setText(
                    "走行試験未成功・グラフ生成完了"
                    "（実行ログを確認してください）"
                )
            else:
                self.status.setText(
                    "走行試験 PASS・グラフ生成完了"
                )
            self.output.appendPlainText(
                "\n結果フォルダ: " + str(self.plots_path)
            )

        self.update_buttons()

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.record_result_metadata(
                "ERROR",
                "Failed to start process: "
                + self.process.errorString(),
            )
            self.status.setText(
                "プロセスを起動できませんでした"
            )
            self.output.appendPlainText(
                self.process.errorString()
            )
            self.update_buttons()

    def stop_test(self):
        if (
            self.process.state()
            == QProcess.ProcessState.NotRunning
        ):
            return

        self.cancelled = True
        self.process.kill()

        self.status.setText("試験を中止しています")

    def closeEvent(self, event):
        if (
            self.process.state()
            != QProcess.ProcessState.NotRunning
        ):
            self.cancelled = True
            self.process.kill()
            self.process.waitForFinished(2000)
            self.record_result_metadata(
                "CANCELLED",
                "Dialog closed during execution",
            )

        super().closeEvent(event)
