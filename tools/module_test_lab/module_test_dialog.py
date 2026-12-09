"""Build and run the checkout's owner tests from the project dashboard."""
import codecs
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QLabel, QPlainTextEdit, QPushButton,
    QVBoxLayout,
)

ROOT = Path(__file__).resolve().parents[2]


class ModuleTestDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("担当コードをビルド・試験")
        self.resize(660, 420)
        layout = QVBoxLayout(self)
        self.role = QComboBox()
        self.role.addItems(["Main", "Drive", "Camera"])
        form = QFormLayout()
        form.addRow("担当", self.role)
        layout.addLayout(form)
        self.start = QPushButton("ビルドしてPC試験を実行")
        layout.addWidget(self.start)
        self.status = QLabel("担当を選んで試験を開始してください。")
        layout.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1500)
        layout.addWidget(self.log)
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.start.clicked.connect(self.run_tests)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.finished.connect(self.finished_run)
        self.process.errorOccurred.connect(self.process_error)

    def run_tests(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.log.clear()
        self.set_running(True)
        self.status.setText("ビルド・試験中…")
        self.process.start("bash", ["scripts/test-module.sh", self.role.currentText().lower()])

    def read_output(self):
        text = self.decoder.decode(bytes(self.process.readAllStandardOutput()))
        cursor = self.log.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(text)
        self.log.setTextCursor(cursor)

    def set_running(self, running):
        self.role.setEnabled(not running)
        self.start.setEnabled(not running)

    def finished_run(self, code, status):
        self.read_output()
        passed = code == 0 and status == QProcess.ExitStatus.NormalExit
        self.status.setText("PC試験に合格しました。" if passed else "試験失敗。下のログを確認してください。")
        self.set_running(False)

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.status.setText("起動できませんでした。" + self.process.errorString())
            self.set_running(False)

    def reject(self):
        if self.process.state() == QProcess.ProcessState.NotRunning:
            super().reject()
