"""REGULUSの実コード仮想試験をまとめて実行するGUI。"""

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QProcess, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)


CASES = (
    ("基本ミッション", "regulus_mission_host.py", "basic"),
    ("IMU・気圧時系列", "regulus_timeline_host.py", "text"),
    ("GNSS誘導", "regulus_navigation_host.py", "text"),
    ("異常系・復帰", "regulus_fault_host.py", "text"),
)


def source_hashes(project):
    root = Path(project)
    names = (
        "src/MissionController.cpp",
        "src/MissionState.cpp",
        "include/MissionConfig.h",
    )
    result = {}
    for name in names:
        path = root / name
        if path.is_file():
            result[name] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return result


def parse_result(name, kind, code, stdout, stderr):
    result = {
        "name": name,
        "status": "ERROR",
        "passed": 0,
        "failed": 0,
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": code,
    }

    if kind == "basic":
        try:
            report = json.loads(stdout)
        except ValueError:
            return result

        result["passed"] = report.get("passed", 0)
        result["failed"] = report.get("failed", 0)
        result["source_sha256"] = report.get("source_sha256")
        result["status"] = report.get("status", "ERROR")
        if code != 0 and result["status"] == "PASS":
            result["status"] = "ERROR"
    else:
        passed = re.findall(r"^PASS:\s*(.*)$", stdout, re.M)
        failed = re.findall(r"^FAIL:\s*(.*)$", stdout, re.M)
        marker = re.search(
            r"^RESULT:\s*(PASS|FAIL)\s*$", stdout, re.M
        )
        result["passed"] = len(passed)
        result["failed"] = len(failed)

        if code == 0 and passed and not failed and marker and marker.group(1) == "PASS":
            result["status"] = "PASS"
        elif failed or (marker and marker.group(1) == "FAIL"):
            result["status"] = "FAIL"

    return result


class RegulusSuiteDialog(QDialog):
    def __init__(self, project="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("REGULUS 実コード仮想試験")
        self.resize(850, 650)

        self.running = False
        self.current = None
        self.queue = []
        self.results = []
        self.initial_hashes = {}

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("REGULUS 実コード仮想試験（4種類＋CSV）"))

        row = QHBoxLayout()
        self.path_edit = QLineEdit(project)
        self.path_edit.setPlaceholderText(
            "platformio.ini があるフォルダ"
        )
        row.addWidget(self.path_edit)

        self.browse_button = QPushButton("参照")
        self.browse_button.clicked.connect(self.browse)
        row.addWidget(self.browse_button)
        layout.addLayout(row)

        layout.addWidget(QLabel("実行する試験"))
        self.case_checks = []
        for name, script, kind in CASES:
            check = QCheckBox(name)
            check.setChecked(True)
            layout.addWidget(check)
            self.case_checks.append(check)
            check.toggled.connect(self.update_button)
            check.toggled.connect(self.selection_changed)

        self.csv_check = QCheckBox("CSV時系列試験")
        layout.addWidget(self.csv_check)

        csv_row = QHBoxLayout()
        default_csv = (
            Path(__file__).parent
            / "examples/regulus_csv_scenario.csv"
        )
        self.csv_edit = QLineEdit(str(default_csv))
        self.csv_edit.setPlaceholderText("CSVファイルを選択")
        csv_row.addWidget(self.csv_edit)

        self.csv_browse_button = QPushButton("CSV参照")
        self.csv_browse_button.clicked.connect(self.browse_csv)
        csv_row.addWidget(self.csv_browse_button)
        layout.addLayout(csv_row)

        self.csv_check.toggled.connect(self.selection_changed)
        self.csv_edit.textChanged.connect(self.selection_changed)

        warning = QLabel(
            "注意：選択したC++コードをPC上で実際に実行します。\n"
            "完全なサンドボックスではありません。\n"
            "信頼できるソースコードだけを選択してください。\n"
            "実機への書き込みは行いません。"
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        self.consent = QCheckBox(
            "選択したコードをPCでコンパイル・実行することに同意します"
        )
        layout.addWidget(self.consent)

        buttons = QHBoxLayout()
        self.run_button = QPushButton("選択した試験を実行")
        self.save_button = QPushButton("結果をJSON保存")
        self.save_button.setEnabled(False)
        buttons.addWidget(self.run_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

        self.status = QLabel("未実行")
        layout.addWidget(self.status)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output)

        self.process = QProcess(self)
        self.process.finished.connect(self.process_finished)
        self.process.errorOccurred.connect(self.process_error)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.process_timeout)

        self.timed_out = False

        self.path_edit.textChanged.connect(self.project_changed)
        self.consent.toggled.connect(self.update_button)
        self.run_button.clicked.connect(self.start_tests)
        self.save_button.clicked.connect(self.save_results)

        self.update_button()

    def update_button(self, *_):
        enabled = (
            not self.running
            and self.consent.isChecked()
            and bool(self.path_edit.text().strip())
            and (
                any(c.isChecked() for c in self.case_checks)
                or self.csv_check.isChecked()
            )
            and (
                not self.csv_check.isChecked()
                or bool(self.csv_edit.text().strip())
            )
        )
        self.run_button.setEnabled(enabled)

    def project_changed(self, *_):
        self.consent.setChecked(False)
        self.results = []
        self.save_button.setEnabled(False)
        self.status.setText("未実行")
        self.output.clear()
        self.update_button()

    def selection_changed(self, *_):
        if self.running:
            return
        self.results = []
        self.save_button.setEnabled(False)
        self.status.setText("未実行")
        self.output.clear()
        self.update_button()

    def browse_csv(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "CSV仮想試験ファイルを選択",
            self.csv_edit.text() or str(Path.home()),
            "CSV (*.csv);;すべてのファイル (*)",
        )
        if filename:
            self.csv_edit.setText(filename)

    def browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, "REGULUSプロジェクトを選択",
            self.path_edit.text() or str(Path.home())
        )
        if folder:
            self.path_edit.setText(folder)

    def start_tests(self):
        if not self.run_button.isEnabled():
            return

        self.project = str(
            Path(self.path_edit.text().strip())
            .expanduser().resolve()
        )

        if not (Path(self.project) / "platformio.ini").is_file():
            QMessageBox.warning(
                self, "確認", "platformio.ini がありません"
            )
            return

        self.queue = [
            case for case, check in zip(CASES, self.case_checks)
            if check.isChecked()
        ]

        self.csv_path = ""
        self.csv_sha_before = None

        if self.csv_check.isChecked():
            csv_path = Path(
                self.csv_edit.text().strip()
            ).expanduser().resolve()

            if not csv_path.is_file():
                QMessageBox.warning(
                    self, "CSV確認",
                    "指定されたCSVファイルがありません"
                )
                return

            try:
                from regulus_csv_host import load_scenario
                load_scenario(csv_path)
                csv_sha = hashlib.sha256(
                    csv_path.read_bytes()
                ).hexdigest()
            except (ValueError, OSError) as exc:
                QMessageBox.warning(
                    self, "CSV入力エラー", str(exc)
                )
                return

            self.csv_path = str(csv_path)
            self.csv_sha_before = csv_sha
            self.queue.append((
                "CSV時系列試験", "regulus_csv_host.py", "csv"
            ))

        missing = [
            script for _, script, _ in self.queue
            if not Path(__file__).with_name(script).is_file()
        ]
        if missing:
            QMessageBox.warning(
                self, "確認", "試験ファイルがありません:\n"
                + "\n".join(missing)
            )
            return

        self.running = True
        self.results = []
        self.initial_hashes = source_hashes(self.project)
        self.output.clear()
        self.save_button.setEnabled(False)
        self.path_edit.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.consent.setEnabled(False)
        self.csv_check.setEnabled(False)
        self.csv_edit.setEnabled(False)
        self.csv_browse_button.setEnabled(False)
        for check in self.case_checks:
            check.setEnabled(False)
        self.update_button()
        self.run_next()

    def run_next(self):
        if not self.queue:
            self.finish_suite()
            return

        self.current = self.queue.pop(0)
        name, script, _ = self.current
        self.timed_out = False

        self.status.setText("実行中：" + name)
        self.output.appendPlainText("\n【" + name + "】")

        script_path = Path(__file__).with_name(script)
        self.timer.start(60000)
        args = ["-B", str(script_path), self.project]
        if self.current[2] == "csv":
            args.append(self.csv_path)
        args.append("--trust-cpp")
        self.process.start(sys.executable, args)

    def record_result(self, code, stdout, stderr):
        if self.current is None:
            return

        self.timer.stop()
        name, _, kind = self.current
        result = parse_result(name, kind, code, stdout, stderr)

        if self.timed_out:
            result["status"] = "TIMEOUT"

        if kind == "csv":
            result["csv_path"] = self.csv_path
            result["csv_sha256_before"] = self.csv_sha_before

            try:
                after_hash = hashlib.sha256(
                    Path(self.csv_path).read_bytes()
                ).hexdigest()
            except OSError:
                after_hash = None

            result["csv_sha256_after"] = after_hash

            if self.csv_sha_before != after_hash:
                result["status"] = "ERROR"
                result["stderr"] += (
                    "\n試験中にCSVが変更されました"
                )

        if kind == "csv":
            result["csv_checks"] = [
                line for line in stdout.splitlines()
                if re.match(
                    r"^(?:PASS|FAIL):\s+\d+\s+ms\s+期待=",
                    line
                )
            ]

        self.results.append(result)
        self.output.appendPlainText(
            f"結果: {result['status']}  "
            f"成功 {result['passed']} / 失敗 {result['failed']}"
        )

        if kind == "csv" and result["csv_checks"]:
            self.output.appendPlainText(
                "\n".join(result["csv_checks"])
            )

        if result["status"] != "PASS":
            self.output.appendPlainText(
                (stdout + "\n" + stderr)[-5000:]
            )

        self.current = None
        self.run_next()

    def process_finished(self, code, exit_status):
        if self.current is None:
            return

        stdout = bytes(
            self.process.readAllStandardOutput()
        ).decode("utf-8", errors="replace")
        stderr = bytes(
            self.process.readAllStandardError()
        ).decode("utf-8", errors="replace")

        if exit_status != QProcess.ExitStatus.NormalExit:
            code = -1

        self.record_result(code, stdout, stderr)

    def process_error(self, error):
        if self.current is None:
            return
        if error == QProcess.ProcessError.FailedToStart:
            self.record_result(
                -1, "", self.process.errorString()
            )

    def process_timeout(self):
        if self.current is not None:
            self.timed_out = True
            self.process.kill()

    def finish_suite(self):
        self.running = False
        self.path_edit.setEnabled(True)
        self.browse_button.setEnabled(True)
        self.consent.setEnabled(True)
        self.csv_check.setEnabled(True)
        self.csv_edit.setEnabled(True)
        self.csv_browse_button.setEnabled(True)
        for check in self.case_checks:
            check.setEnabled(True)

        succeeded = sum(
            r["status"] == "PASS" for r in self.results
        )

        self.final_hashes = source_hashes(self.project)
        source_changed = self.initial_hashes != self.final_hashes

        if source_changed:
            self.status.setText(
                "注意：試験中にソースが変更されました"
            )
        else:
            self.status.setText(
                f"終了：{succeeded}/{len(self.results)}種類 PASS"
            )

        self.output.appendPlainText(
            "\n===== 試験終了 =====\n"
            + self.status.text()
        )
        self.save_button.setEnabled(bool(self.results))
        self.update_button()

    def save_results(self):
        if not self.results or self.running:
            return

        filename, _ = QFileDialog.getSaveFileName(
            self, "結果を保存",
            "regulus_test_results.json",
            "JSON (*.json)"
        )
        if not filename:
            return

        report = {
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "project": self.project,
            "source_hashes_before": self.initial_hashes,
            "source_hashes_after": self.final_hashes,
            "results": self.results,
        }

        try:
            Path(filename).write_text(
                json.dumps(report, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
        except OSError as exc:
            QMessageBox.warning(self, "保存エラー", str(exc))
        else:
            self.output.appendPlainText(
                "\nJSON保存先：" + filename
            )

    def reject(self):
        if self.running:
            self.status.setText("試験実行中は閉じられません")
            return
        super().reject()

    def closeEvent(self, event):
        if self.running:
            event.ignore()
            return
        super().closeEvent(event)
