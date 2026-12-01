"""PlatformIOプロジェクトの確認とPCロジック試験GUI。"""

import configparser
import json
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
    QGroupBox, QGridLayout,
    QLabel, QLineEdit, QPushButton, QFileDialog, QComboBox,
    QPlainTextEdit, QCheckBox, QMessageBox,
)


from platformio_cansat_profile import (
    inspect_project as inspect_cansat_project,
)

from platformio_build_runner import (
    prepare_build, summarize_build_output,
)


from platformio_process_stop import request_stop
from platformio_build_group import (
    capture_build_group,
    group_members,
    signal_build_group,
)
from time import sleep
from PySide6.QtCore import QTimer


class PlatformIOProjectTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QScrollArea.NoFrame)
        self.page_scroll.setMinimumSize(0, 0)
        outer.addWidget(self.page_scroll)

        body = QWidget()
        self.page_scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(18, 16, 18, 20)
        layout.setSpacing(12)

        title = QLabel("PlatformIO プロジェクト検証")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title)

        note = QLabel(
            "プロジェクトの構成を確認し、対応するC++判断ロジックを"
            "PC上で検証します。ESP32への書き込みは行いません。"
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        project_box = QGroupBox("01  対象プロジェクト")
        project_layout = QVBoxLayout(project_box)
        project_layout.setSpacing(8)
        layout.addWidget(project_box)

        row = QHBoxLayout()
        self.path_edit = QLineEdit()

        default = (
            Path.home() / "INO-module-lab"
            / "reference" / "regulus"
        )
        if (default / "platformio.ini").is_file():
            self.path_edit.setText(str(default))

        self.path_edit.setPlaceholderText(
            "platformio.iniがあるフォルダを選択"
        )
        row.addWidget(self.path_edit)

        browse = QPushButton("参照")
        browse.clicked.connect(self.choose_project)
        row.addWidget(browse)
        project_layout.addLayout(row)

        project_layout.addWidget(QLabel("PlatformIO ビルド環境"))
        self.env_combo = QComboBox()
        self.env_combo.setObjectName("cansat_environment_combo")
        self.env_combo.currentIndexChanged.connect(
            self.environment_changed
        )
        self.env_combo.currentIndexChanged.connect(
            self.update_build_button
        )
        project_layout.addWidget(self.env_combo)

        self.profile_label = QLabel("コード分類: 未確認")
        self.profile_label.setWordWrap(True)
        project_layout.addWidget(self.profile_label)

        self.support_label = QLabel(
            "実コード仮想試験の対応状況: 未確認"
        )
        self.support_label.setWordWrap(True)
        project_layout.addWidget(self.support_label)

        # ビルド操作とPC試験を左右に分割
        main_grid = QGridLayout()
        main_grid.setSpacing(12)
        main_grid.setColumnStretch(0, 1)
        main_grid.setColumnStretch(1, 1)
        layout.addLayout(main_grid)

        build_box = QGroupBox("02  ビルド・構成確認")
        build_layout = QVBoxLayout(build_box)
        build_layout.setSpacing(8)
        main_grid.addWidget(build_box, 0, 0)

        pc_box = QGroupBox("03  C++ロジックのPC試験")
        pc_layout = QVBoxLayout(pc_box)
        pc_layout.setSpacing(8)
        main_grid.addWidget(pc_box, 0, 1)

        self.inspect_button = QPushButton(
            "プロジェクト構成を確認"
        )
        self.inspect_button.clicked.connect(
            lambda: self.start_check(False)
        )
        build_layout.addWidget(self.inspect_button)

        self.trusted = QCheckBox(
            "選択したC++コードを信頼し、PC上で"
            "コンパイル・実行することに同意します"
        )
        pc_layout.addWidget(self.trusted)

        self.test_button = QPushButton(
            "REGULUS MissionStateをPC試験"
        )
        self.test_button.setEnabled(False)
        self.trusted.toggled.connect(
            self.update_test_button
        )
        self.test_button.clicked.connect(
            lambda: self.start_check(True)
        )
        pc_layout.addWidget(self.test_button)

        self.build_button = QPushButton(
            "PlatformIO：選択環境をビルド"
        )
        self.build_button.setObjectName(
            "platformio_build_button"
        )
        self.build_button.setEnabled(False)
        self.build_button.clicked.connect(
            self.start_platformio_build
        )
        build_layout.addWidget(self.build_button)

        self.cancel_build_button = QPushButton("ビルド停止")
        self.cancel_build_button.setObjectName(
            "platformio_cancel_build_button"
        )
        self.cancel_build_button.setProperty(
            "v13Role", "danger"
        )
        self.cancel_build_button.setEnabled(False)
        self.cancel_build_button.clicked.connect(
            self.cancel_platformio_build
        )
        build_layout.addWidget(self.cancel_build_button)

        self.build_status = QLabel("ビルド: 未実行")
        self.build_status.setWordWrap(True)
        build_layout.addWidget(self.build_status)
        build_layout.addStretch(1)

        self.build_output = QPlainTextEdit()
        self.build_output.setReadOnly(True)
        self.build_output.setMinimumHeight(150)
        build_log_box = QGroupBox(
            "04  PlatformIOビルドログ"
        )
        build_log_layout = QVBoxLayout(build_log_box)
        build_log_layout.addWidget(self.build_output)
        layout.addWidget(build_log_box)

        self.status = QLabel("未実行")
        pc_layout.addWidget(self.status)
        pc_layout.addStretch(1)

        tools_box = QGroupBox(
            "05  REGULUSセンサー解析・仮想試験"
        )
        tools_grid = QGridLayout(tools_box)
        tools_grid.setSpacing(8)
        for column in range(3):
            tools_grid.setColumnStretch(column, 1)
        layout.addWidget(tools_box)

        self.imu_button = QPushButton('REGULUS IMUログ解析…')
        self.imu_button.clicked.connect(self.open_imu_log_dialog)
        tools_grid.addWidget(self.imu_button, 0, 0)

        self.baro_button = QPushButton('REGULUS HP203B 気圧ログ解析…')
        self.baro_button.clicked.connect(self.open_baro_log_dialog)
        tools_grid.addWidget(self.baro_button, 0, 1)

        self.gnss_button = QPushButton('REGULUS GNSSログ解析…')
        self.gnss_button.clicked.connect(self.open_gnss_log_dialog)
        tools_grid.addWidget(self.gnss_button, 0, 2)

        self.mission_host_button = QPushButton('REGULUS ミッション仮想試験…')
        self.mission_host_button.clicked.connect(self.open_mission_host_dialog)
        tools_grid.addWidget(self.mission_host_button, 1, 0)

        self.suite_button = QPushButton(
            "REGULUS 仮想試験（4種類＋CSV）…"
        )
        self.suite_button.clicked.connect(
            self.open_regulus_suite_dialog
        )
        tools_grid.addWidget(self.suite_button, 1, 1)

        self.closed_loop_button = QPushButton(
            "REGULUS 2D閉ループ走行…"
        )
        self.closed_loop_button.clicked.connect(
            self.open_closed_loop_dialog
        )
        tools_grid.addWidget(self.closed_loop_button, 1, 2)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(220)
        pc_log_box = QGroupBox(
            "06  プロジェクト構成・PC試験ログ"
        )
        pc_log_layout = QVBoxLayout(pc_log_box)
        pc_log_layout.addWidget(self.output)
        layout.addWidget(pc_log_box)
        layout.addStretch(1)

        self.process = QProcess(self)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.process.finished.connect(
            lambda *_: self.update_build_button()
        )

        self.build_process = QProcess(self)
        self.build_process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )
        self.build_process.readyReadStandardOutput.connect(
            self.read_platformio_output
        )
        self.build_process.finished.connect(
            self.platformio_build_finished
        )
        self.build_process.errorOccurred.connect(
            self.platformio_build_error
        )
        self.build_process.stateChanged.connect(
            self.update_build_button
        )
        self.build_process.started.connect(
            self._begin_build_group_capture
        )
        self._build_cancel_requested = False
        self._build_group_identity = None
        self._build_cleanup_pending = False
        self._build_capture_failed = False
        self._build_handshake_pending = False
        self._build_handshake_buffer = b""
        self._build_capture_generation = 0
        self._build_capture_attempt = 0
        self._build_log = ""
        self.path_edit.textChanged.connect(self.project_changed)

        self.testing = False
        self.profiles = {}
        self._profile_error = ''
        self.refresh_profiles()

        app = QApplication.instance()
        if app:
            app.aboutToQuit.connect(self.stop_process)
            app.aboutToQuit.connect(self.stop_platformio_build)

    def update_test_button(self, checked=None):
        self.test_button.setEnabled(
            self.trusted.isChecked()
            and getattr(self, "_regulus_ready", False)
            and self.process.state()
                == QProcess.ProcessState.NotRunning
        )

    def project_changed(self, _text):
        self.trusted.setChecked(False)
        self.refresh_profiles()
        self.update_test_button()

    def refresh_profiles(self):
        """読み取り専用でビルド環境と分類結果を取得する。"""
        previous = self.env_combo.currentData()
        self.env_combo.blockSignals(True)
        self.env_combo.clear()
        self.profiles = {}
        self._profile_error = ""

        raw = self.path_edit.text().strip()

        if not raw:
            self._profile_error = "プロジェクトを選択してください"
        else:
            project = Path(raw).expanduser()
            if not (project / "platformio.ini").is_file():
                self._profile_error = (
                    "platformio.iniが見つかりません"
                )
            else:
                try:
                    profiles = inspect_cansat_project(project)
                except (
                    OSError, ValueError, configparser.Error
                ) as exc:
                    self._profile_error = (
                        f"分類できません: {exc}"
                    )
                else:
                    for profile in profiles:
                        name = profile["environment"]
                        self.profiles[name] = profile
                        self.env_combo.addItem(name, name)

        index = self.env_combo.findData(previous)
        if index < 0:
            index = self.env_combo.findData("firmware")
        if index < 0 and self.env_combo.count() > 0:
            index = 0

        if index >= 0:
            self.env_combo.setCurrentIndex(index)

        self.env_combo.blockSignals(False)
        self.env_combo.setEnabled(self.env_combo.count() > 0)
        self.environment_changed()
        self.update_build_button()

    def environment_changed(self, _index=None):
        """選択環境の役割と、確認済み試験の対応を表示。"""
        self.trusted.setChecked(False)

        name = self.env_combo.currentData()
        profile = self.profiles.get(name)

        if profile is None:
            self.profile_label.setText(
                self._profile_error or "コード分類: 未確認"
            )
        else:
            self.profile_label.setText(
                f"コード分類: {profile['role']}\n"
                f"静的判定: {profile['support']}"
            )

        known_project = (
            Path.home() / "INO-module-lab"
            / "reference" / "regulus"
        ).resolve()
        selected_project = Path(
            self.path_edit.text().strip() or "."
        ).expanduser().resolve()

        supported_envs = {
            "firmware",
            "baremetal",
            "baremetal_espnow",
            "freertos_flight",
            "freertos_flight_mock",
        }

        ready = (
            profile is not None
            and selected_project == known_project
            and name in supported_envs
            and profile["role"].startswith("ミッション制御")
        )

        self.suite_button.setEnabled(ready)

        if ready:
            message = (
                "REGULUSのMissionController/State実コード試験に対応。"
                "選択したPlatformIO環境全体の実行ではありません。"
            )
        else:
            message = (
                "この選択に対するREGULUS実コード仮想試験は"
                "未対応です。構成確認・ログ解析は利用できます。"
            )

        self.support_label.setText(message)
        self.suite_button.setToolTip(message)

        # 3種類の実コード試験で対応条件を統一
        self._regulus_ready = ready
        self.mission_host_button.setEnabled(ready)
        self.mission_host_button.setToolTip(message)
        self.closed_loop_button.setEnabled(ready)
        self.closed_loop_button.setToolTip(message)
        self.update_test_button()

    def open_mission_host_dialog(self):
        if not getattr(self, "_regulus_ready", False):
            self.status.setText(
                "この環境ではREGULUSミッション試験は未対応です"
            )
            return

        from regulus_mission_host_dialog import RegulusMissionHostDialog
        dialog = RegulusMissionHostDialog(self)
        dialog.exec()

    def open_regulus_suite_dialog(self):
        if not self.suite_button.isEnabled():
            QMessageBox.information(
                self, "未対応",
                "選択したプロジェクト・ビルド環境は"
                "REGULUS仮想試験の対象ではありません。"
            )
            return

        from regulus_suite_dialog import RegulusSuiteDialog

        dialog = RegulusSuiteDialog(
            self.path_edit.text().strip(), self
        )
        dialog.exec()

    def open_closed_loop_dialog(self):
        if not getattr(self, "_regulus_ready", False):
            self.status.setText(
                "この環境では2D閉ループ走行試験は未対応です"
            )
            return

        from regulus_closed_loop_dialog import (
            RegulusClosedLoopDialog,
        )

        dialog = RegulusClosedLoopDialog(
            self.path_edit.text().strip(),
            self,
        )
        dialog.exec()

    def open_gnss_log_dialog(self):
        from regulus_gnss_log_dialog import RegulusGNSSLogDialog
        dialog = RegulusGNSSLogDialog(self)
        dialog.exec()

    def open_baro_log_dialog(self):
        from regulus_baro_log_dialog import RegulusBaroLogDialog
        dialog = RegulusBaroLogDialog(self)
        dialog.exec()

    def open_imu_log_dialog(self):
        from regulus_imu_log_dialog import RegulusIMULogDialog
        dialog = RegulusIMULogDialog(self)
        dialog.exec()

    def choose_project(self):
        directory = QFileDialog.getExistingDirectory(
            self, "PlatformIOプロジェクトを選択",
            self.path_edit.text() or str(Path.home())
        )
        if directory:
            self.path_edit.setText(directory)


    def _begin_build_group_capture(self):
        """Record the isolated session after the runner starts."""
        self._build_capture_generation += 1
        self._build_capture_attempt = 0
        generation = self._build_capture_generation

        if self._build_handshake_pending:
            QTimer.singleShot(
                5000,
                lambda token=generation:
                    self._handshake_timeout(token)
            )
            return

        self._capture_build_group(generation)

    def _capture_build_group(self, generation):
        if generation != self._build_capture_generation:
            return

        if (
            self.build_process.state()
            == QProcess.ProcessState.NotRunning
        ):
            return

        pid = int(self.build_process.processId())

        if pid > 1:
            identity = capture_build_group(pid)

            if identity is not None:
                self._build_group_identity = identity
                self.update_build_button()
                return

        self._build_capture_attempt += 1

        # QProcess.started の直後は、子がまだ
        # os.setsid() を終えていないことがある。
        if self._build_capture_attempt < 80:
            QTimer.singleShot(
                25,
                lambda token=generation:
                    self._capture_build_group(token)
            )
        else:
            self._build_capture_failed = True
            self.build_status.setText(
                "ビルド: 専用プロセスグループの識別に失敗\n"
                "安全確認ができないため再ビルドを禁止"
            )
            self.update_build_button()

    def _verify_build_cleanup(self, generation):
        """Check the result of the final stop request."""
        if generation != self._build_capture_generation:
            return

        identity = self._build_group_identity
        if identity is None:
            return

        members = group_members(identity)

        if members == ():
            self._build_cleanup_pending = False
            self.build_status.setText(
                self.build_status.text()
                + "\n残存プロセスの終了を確認"
            )
        else:
            self._build_cleanup_pending = True
            self.build_status.setText(
                self.build_status.text()
                + "\n停止後もプロセスの残存または"
                "安全性の未確認があります"
            )

        self.update_build_button()

    def _cleanup_build_group_async(
        self, generation, *, force=False
    ):
        """Clean up verified children without blocking the GUI."""
        if generation != self._build_capture_generation:
            return

        identity = self._build_group_identity
        if identity is None:
            return

        members = group_members(identity)

        if members is None:
            self._build_cleanup_pending = True
            self.build_status.setText(
                self.build_status.text()
                + "\nグループ識別情報を確認できず"
                "自動停止を中止しました"
            )
            self.update_build_button()
            return

        if not members:
            self._verify_build_cleanup(generation)
            return

        self._build_cleanup_pending = True

        outcome = signal_build_group(
            identity, force=force
        )

        if outcome not in ("group", "empty"):
            self.build_status.setText(
                self.build_status.text()
                + f"\n停止要求に失敗: {outcome}"
            )
            self.update_build_button()
            return

        if force:
            QTimer.singleShot(
                250,
                lambda token=generation:
                    self._verify_build_cleanup(token)
            )
        else:
            QTimer.singleShot(
                900,
                lambda token=generation:
                    self._cleanup_build_group_async(
                        token, force=True
                    )
            )

    def update_build_button(self, *_):
        """Enable build only for a validated sandbox and environment."""
        idle = (
            self.build_process.state()
            == QProcess.ProcessState.NotRunning
            and self.process.state()
            == QProcess.ProcessState.NotRunning
        )

        if idle and self._build_group_identity is not None:
            remaining = group_members(
                self._build_group_identity
            )
            if remaining is None or remaining:
                idle = False

        if self._build_cleanup_pending:
            idle = False

        if self._build_capture_failed:
            idle = False

        ready = False
        environment = self.env_combo.currentData()

        if idle and isinstance(environment, str) and environment:
            try:
                prepare_build(
                    self.path_edit.text().strip(),
                    environment,
                )
                ready = True
            except (
                OSError, ValueError,
                TypeError, configparser.Error,
            ):
                ready = False

        self.build_button.setEnabled(
            ready and not self._build_cancel_requested
        )
        self.cancel_build_button.setEnabled(
            self.build_process.state()
            != QProcess.ProcessState.NotRunning
            and not self._build_cancel_requested
        )

    def start_platformio_build(self):
        """Build the selected environment after explicit confirmation."""
        if (
            self.build_process.state()
            != QProcess.ProcessState.NotRunning
            or self.process.state()
            != QProcess.ProcessState.NotRunning
        ):
            return

        if self._build_capture_failed:
            self.build_status.setText(
                "前回のビルドのプロセス識別に失敗しました。"
                "安全確認ができないため再ビルドを禁止します。"
            )
            return

        if self._build_cleanup_pending:
            self.build_status.setText(
                "前回のビルドの終了確認が未完了です。"
            )
            return

        if self._build_group_identity is not None:
            remaining = group_members(
                self._build_group_identity
            )

            if remaining is None or remaining:
                self.build_status.setText(
                    "前回のビルドプロセスが残っているか、"
                    "安全性を確認できません。"
                    "次のビルドを開始できません。"
                )
                self.update_build_button()
                return

        try:
            plan = prepare_build(
                self.path_edit.text().strip(),
                self.env_combo.currentData(),
            )
        except (
            OSError, ValueError,
            TypeError, configparser.Error,
        ) as exc:
            self.build_status.setText(
                f"ビルド対象の確認に失敗: {exc}"
            )
            return

        message = (
            f"プロジェクト:\n{plan['project']}\n\n"
            f"環境: {plan['environment']}\n\n"
            "選択した環境をPlatformIOでビルドします。\n"
            "実機への書き込みは行いません。\n\n"
            "ビルド時にはプロジェクト内の追加スクリプトが"
            "実行される場合があります。\n"
            "信頼できる検証用コピーであることを確認し、"
            "実行しますか？"
        )

        answer = QMessageBox.question(
            self,
            "PlatformIOビルドの確認",
            message,
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self._build_cancel_requested = False
        self._build_group_identity = None
        self._build_cleanup_pending = False
        self._build_capture_failed = False

        # 検証済みのPlatformIO runコマンドでは
        # 開始許可ハンドシェイクを使用する。
        # 従来のPython模擬テストはそのまま維持する。
        default_handshake = (
            Path(plan["program"]).name == "pio"
            and plan["arguments"][:1] == ["run"]
        )
        self._build_handshake_pending = bool(
            plan.get("session_handshake", default_handshake)
        )
        self._build_handshake_buffer = b""

        self._build_capture_generation += 1
        self._build_log = ""
        self.build_output.clear()
        self.build_status.setText(
            f"ビルド実行中: {plan['environment']}"
        )
        self.build_button.setEnabled(False)
        self.inspect_button.setEnabled(False)
        self.test_button.setEnabled(False)

        process_env = QProcessEnvironment.systemEnvironment()
        process_env.insert(
            "PLATFORMIO_CORE_DIR", plan["core_dir"]
        )

        self.build_process.setProcessEnvironment(process_env)
        self.build_process.setWorkingDirectory(plan["project"])
        # 専用セッションでPlatformIOを起動する。
        # 停止処理のグループ対応は次の工程で行う。
        session_runner = Path(__file__).with_name(
            "platformio_build_session.py"
        )

        self.build_process.start(
            sys.executable,
            [
                "-B",
                str(session_runner),
                *(
                    ["--wait-go"]
                    if self._build_handshake_pending
                    else []
                ),
                plan["program"],
                *plan["arguments"],
            ],
        )

    def _handshake_timeout(self, generation):
        """Reject a runner that never completes its handshake."""
        if generation != self._build_capture_generation:
            return

        if self._build_handshake_pending:
            self._reject_build_handshake(
                "準備完了通知のタイムアウト"
            )

    def _reject_build_handshake(self, reason):
        """Fail closed: never authorize an unverified build."""
        if not self._build_handshake_pending:
            return

        self._build_handshake_pending = False
        self._build_handshake_buffer = b""
        self._build_capture_failed = True

        self.build_status.setText(
            "ビルド起動を中止: "
            + reason
            + "\n安全確認ができないため再ビルドを禁止"
        )
        self.update_build_button()

        if (
            self.build_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            request_stop(self.build_process)

    def _accept_build_handshake(self, line):
        """Verify the dedicated session before sending GO."""
        try:
            parts = line.decode("ascii").split()

            if (
                len(parts) != 4
                or parts[0] != "PLATFORMIO_SESSION_READY"
            ):
                raise ValueError("Unexpected ready message")

            reported_pid, pgid, sid = map(
                int, parts[1:]
            )
            process_pid = int(
                self.build_process.processId()
            )

            if (
                process_pid <= 1
                or reported_pid != process_pid
                or pgid != process_pid
                or sid != process_pid
            ):
                raise ValueError("Process identity mismatch")

            identity = capture_build_group(process_pid)

            if (
                identity is None
                or identity.pgid != process_pid
            ):
                raise ValueError(
                    "Cannot verify isolated session"
                )

            if self._build_cancel_requested:
                raise ValueError(
                    "Build cancellation already requested"
                )

        except (UnicodeError, ValueError, TypeError) as exc:
            self._reject_build_handshake(
                f"専用セッションを確認できません: {exc}"
            )
            return

        # 開始許可を送る前に識別情報を保持する。
        self._build_group_identity = identity
        self._build_handshake_pending = False
        self._build_handshake_buffer = b""

        written = self.build_process.write(b"GO\n")

        if written != 3:
            self._build_handshake_pending = True
            self._reject_build_handshake(
                "開始許可の送信に失敗"
            )
            return

        self.build_status.setText(
            "ビルド実行中: 専用セッション確認済み"
        )
        self.update_build_button()

    def read_platformio_output(self):
        raw = bytes(
            self.build_process.readAllStandardOutput()
        )

        if not raw:
            return

        if self._build_handshake_pending:
            self._build_handshake_buffer += raw

            # 起動プロトコルの異常な長さを拒否する。
            if len(self._build_handshake_buffer) > 512:
                self._reject_build_handshake(
                    "準備完了メッセージが長すぎます"
                )
                return

            if b"\n" not in self._build_handshake_buffer:
                return

            line, _, remainder = (
                self._build_handshake_buffer.partition(b"\n")
            )

            self._accept_build_handshake(line)

            if self._build_capture_failed:
                return

            raw = remainder

        if raw:
            chunk = raw.decode(
                "utf-8", errors="replace"
            )
            self._build_log = (
                self._build_log + chunk
            )[-500000:]
            self.build_output.setPlainText(
                self._build_log[-20000:]
            )

    def platformio_build_finished(self, exit_code, exit_status):
        self.read_platformio_output()

        if self._build_handshake_pending:
            self._build_handshake_pending = False
            self._build_handshake_buffer = b""
            self._build_capture_failed = True

        result = summarize_build_output(
            self._build_log, exit_code
        )

        cancelled = self._build_cancel_requested
        self._build_cancel_requested = False

        if cancelled:
            result["status"] = "CANCELLED"
        elif exit_status != QProcess.ExitStatus.NormalExit:
            result["status"] = "FAILED"

        ram = result["ram_percent"]
        flash = result["flash_percent"]

        ram_text = f"{ram}%" if ram is not None else "不明"
        flash_text = (
            f"{flash}%" if flash is not None else "不明"
        )

        self.build_status.setText(
            f"ビルド: {'キャンセル' if cancelled else result['status']}  "
            f"終了コード: {exit_code}\n"
            f"警告: {result['warning_count']}件  "
            f"エラー: {result['error_count']}件\n"
            f"RAM: {ram_text}  Flash: {flash_text}"
        )

        if self._build_group_identity is None:
            self._build_capture_failed = True
            self.build_status.setText(
                self.build_status.text()
                + "\n専用プロセスグループの識別情報を"
                "取得できませんでした（再ビルド禁止）"
            )

        if self._build_group_identity is not None:
            remaining = group_members(
                self._build_group_identity
            )

            if remaining is None:
                self.build_status.setText(
                    self.build_status.text()
                    + "\nプロセスグループの安全性を"
                    "確認できません（再ビルドを制限）"
                )
            elif remaining:
                self.build_status.setText(
                    self.build_status.text()
                    + f"\n残存プロセス: {len(remaining)}件"
                    "（停止未完了・再ビルドを制限）"
                )

        self.inspect_button.setEnabled(True)
        self.update_test_button()
        self.update_build_button()

        if self._build_group_identity is not None:
            remaining = group_members(
                self._build_group_identity
            )

            if remaining:
                self._build_cleanup_pending = True
                self.update_build_button()
                QTimer.singleShot(
                    250,
                    lambda token=self._build_capture_generation:
                        self._cleanup_build_group_async(token)
                )

    def platformio_build_error(self, _error):
        if _error != QProcess.ProcessError.FailedToStart:
            return

        # 起動に失敗した場合はビルド本体が存在しない。
        # 残ったハンドシェイク待機状態とタイマーを解除する。
        self._build_handshake_pending = False
        self._build_handshake_buffer = b""
        self._build_capture_generation += 1

        if (
            self.build_process.state()
            == QProcess.ProcessState.NotRunning
        ):
            self.build_status.setText(
                "ビルド起動エラー: "
                + self.build_process.errorString()
            )
            self.inspect_button.setEnabled(True)
            self.update_test_button()
            self.update_build_button()

    def cancel_platformio_build(self):
        """Cancel a running build at the user's request."""
        if (
            self.build_process.state()
            == QProcess.ProcessState.NotRunning
        ):
            return

        if self._build_cancel_requested:
            return

        self._build_cancel_requested = True
        self.build_status.setText(
            "ビルド: キャンセル処理中"
        )
        self.cancel_build_button.setEnabled(False)
        request_stop(self.build_process)

    def stop_platformio_build(self):
        """Stop the build and its verified group on application exit."""
        self._build_capture_generation += 1
        identity = self._build_group_identity

        if (
            self.build_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            if identity is not None:
                outcome = signal_build_group(identity)
                if outcome not in ("group", "empty"):
                    request_stop(self.build_process)
            else:
                request_stop(self.build_process)

            if not self.build_process.waitForFinished(1000):
                if identity is not None:
                    outcome = signal_build_group(
                        identity, force=True
                    )
                    if outcome not in ("group", "empty"):
                        request_stop(
                            self.build_process, force=True
                        )
                else:
                    request_stop(
                        self.build_process, force=True
                    )

                self.build_process.waitForFinished(2000)

        if identity is None:
            return

        members = group_members(identity)

        if members is None:
            self._build_cleanup_pending = True
            return

        if members:
            signal_build_group(identity)

            for _ in range(16):
                members = group_members(identity)
                if members is None or not members:
                    break
                sleep(0.05)

            if members:
                signal_build_group(identity, force=True)

                for _ in range(40):
                    members = group_members(identity)
                    if members is None or not members:
                        break
                    sleep(0.05)

        members = group_members(identity)
        self._build_cleanup_pending = (
            members is None or bool(members)
        )
        self.update_build_button()

    def start_check(self, testing):
        if (
            self.process.state() != QProcess.ProcessState.NotRunning
            or self.build_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            return

        if testing and not getattr(self, "_regulus_ready", False):
            self.status.setText(
                "選択した環境ではMissionState実コード試験は未対応です"
            )
            return

        root = Path(
            self.path_edit.text().strip()
        ).expanduser().resolve()

        if not (root / "platformio.ini").is_file():
            QMessageBox.warning(
                self, "確認",
                "platformio.iniがあるフォルダを指定してください。"
            )
            return

        if testing and not self.trusted.isChecked():
            QMessageBox.warning(
                self, "確認",
                "信頼できるコードであることを確認してください。"
            )
            return

        script = Path(__file__).with_name(
            "platformio_project_probe.py"
        )

        if not script.is_file():
            QMessageBox.warning(
                self, "確認", "検証モジュールが見つかりません。"
            )
            return

        self.testing = testing

        args = ["-B", str(script), str(root)]
        if testing:
            args.append("--test-mission-state")

        self.inspect_button.setEnabled(False)
        self.test_button.setEnabled(False)
        self.status.setText("PC試験中..." if testing else "確認中...")
        self.output.setPlainText("処理を実行しています。")

        self.build_button.setEnabled(False)
        self.process.start(sys.executable, args)

    def finished(self, exit_code, exit_status):
        self.inspect_button.setEnabled(True)
        self.update_test_button()

        if (
            exit_code != 0
            or exit_status != QProcess.ExitStatus.NormalExit
        ):
            error = bytes(
                self.process.readAllStandardError()
            ).decode("utf-8", errors="replace")
            self.status.setText("検証に失敗しました")
            self.output.setPlainText(error)
            return

        try:
            raw = bytes(
                self.process.readAllStandardOutput()
            ).decode("utf-8")
            data = json.loads(raw)
        except (UnicodeError, ValueError) as exc:
            self.status.setText("結果を読み取れません")
            self.output.setPlainText(str(exc))
            return

        lines = [
            "【プロジェクト】",
            data.get("project", ""),
            "",
            "【開発環境】",
        ]

        for env in data.get("environments", []):
            lines.append(
                f"{env['name']} / "
                f"{env['board']} / {env['framework']}"
            )

        lines += ["", "【ソースコード】"]

        for group, files in data.get("files", {}).items():
            lines.append(f"{group}: {len(files)}ファイル")
            for name in files:
                lines.append(f"  {name}")

        result = data.get("mission_state_test")

        if result is not None:
            lines += [
                "",
                "【REGULUS MissionState試験】",
                f"結果: {result.get('status', '不明')}",
                result.get("output", ""),
                result.get("reason", ""),
                result.get("details", ""),
            ]
            self.status.setText(
                f"PC試験: {result.get('status', '不明')}"
            )
        else:
            self.status.setText("プロジェクト確認完了")

        self.output.setPlainText("\n".join(lines))

    def process_error(self, error):
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self.inspect_button.setEnabled(True)
            self.update_test_button()
            self.status.setText(
                "実行エラー: " + self.process.errorString()
            )

    def stop_process(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.process.waitForFinished(1000)
