"""Project-scoped extension manager.

Remote content is fetched only on explicit user action.
Review, approval, and enablement are separate operations.
No extension code is executed.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from project_extension_registry import list_entries, set_enabled
from project_extension_remote import fetch_project_manifest
from project_extension_approval import approve_manifest


class ExtensionManagerDialog(QDialog):
    changesSaved = Signal()

    def __init__(self, project_id, parent=None):
        super().__init__(parent)

        if not isinstance(project_id, str) or not project_id:
            raise ValueError("プロジェクトIDが必要です")

        self.project_id = project_id
        self._reviewed = None
        self._checks = {}
        self._local_ready = False

        self.setObjectName("projectExtensionManager")
        self.setWindowTitle("プロジェクト拡張機能管理")
        self.resize(760, 650)

        root = QVBoxLayout(self)
        root.setSpacing(12)

        heading = QLabel("プロジェクト拡張機能")
        heading.setObjectName("extensionManagerTitle")
        root.addWidget(heading)

        note = QLabel(
            "拡張機能の定義を確認・承認し、"
            "このプロジェクトでの有効化状態を設定します。"
            "有効化しても拡張コードは自動実行されません。"
        )
        note.setWordWrap(True)
        note.setTextFormat(Qt.PlainText)
        root.addWidget(note)

        local_heading = QLabel("登録済みの拡張機能")
        root.addWidget(local_heading)

        self.local_scroll = QScrollArea()
        self.local_scroll.setWidgetResizable(True)
        self.local_scroll.setObjectName("extensionManagerLocalList")
        root.addWidget(self.local_scroll, 2)

        local_actions = QHBoxLayout()

        self.reload_button = QPushButton("一覧を更新")
        self.reload_button.clicked.connect(self.reload_local)
        local_actions.addWidget(self.reload_button)

        self.save_button = QPushButton("有効化設定を保存")
        self.save_button.setObjectName("extensionManagerSave")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self.save_enabled)
        local_actions.addWidget(self.save_button)

        root.addLayout(local_actions)

        remote_heading = QLabel("GitHubの拡張機能定義")
        root.addWidget(remote_heading)

        self.review_area = QPlainTextEdit()
        self.review_area.setObjectName("extensionManagerReview")
        self.review_area.setReadOnly(True)
        self.review_area.setPlaceholderText(
            "「GitHubの内容を確認」を押すと、"
            "取得元・ブランチ・内容が表示されます。"
        )
        root.addWidget(self.review_area, 2)

        remote_actions = QHBoxLayout()

        self.review_button = QPushButton("GitHubの内容を確認")
        self.review_button.setObjectName("extensionManagerReviewButton")
        self.review_button.clicked.connect(self.review_remote)
        remote_actions.addWidget(self.review_button)

        self.approve_button = QPushButton("確認した内容を承認・取り込み")
        self.approve_button.setObjectName("extensionManagerApprove")
        self.approve_button.setEnabled(False)
        self.approve_button.clicked.connect(self.approve_reviewed)
        remote_actions.addWidget(self.approve_button)

        root.addLayout(remote_actions)

        self.message = QLabel()
        self.message.setObjectName("extensionManagerMessage")
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        root.addWidget(self.message)

        close_button = QPushButton("閉じる")
        close_button.clicked.connect(self.accept)
        root.addWidget(close_button)

        self.setStyleSheet("""
            QDialog#projectExtensionManager {
                background: #101E30;
                color: #DCEBF7;
            }
            QLabel {
                color: #DCEBF7;
            }
            QLabel#extensionManagerTitle {
                font-size: 19px;
                font-weight: 700;
            }
            QPushButton {
                background: #244563;
                color: #FFFFFF;
                border: 1px solid #4B6C86;
                border-radius: 6px;
                padding: 9px;
            }
            QPushButton:hover {
                background: #315A7D;
            }
            QPushButton:disabled {
                color: #8497AA;
                background: #1B2B3D;
            }
            QPlainTextEdit, QScrollArea {
                background: #17283D;
                color: #DCEBF7;
                border: 1px solid #39536B;
                border-radius: 6px;
            }
            QCheckBox {
                color: #FFFFFF;
                spacing: 8px;
            }
        """)

        self.reload_local()

    def _set_message(self, message, error=False):
        self.message.setText(message)
        self.message.setStyleSheet(
            "color: #FFB8A9;" if error else "color: #A9EAD5;"
        )

    def _render_entries(self, entries):
        panel = QWidget()
        panel.setObjectName("extensionManagerLocalBody")
        panel.setStyleSheet(
            "QWidget#extensionManagerLocalBody {"
            "background-color: #17283D; border: none; }"
            "QLabel { background: transparent; color: #DCEBF7; }"
        )
        self.local_scroll.viewport().setStyleSheet(
            "background-color: #17283D;"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        checks = {}

        if not entries:
            empty = QLabel("登録済みの拡張機能はありません")
            empty.setTextFormat(Qt.PlainText)
            layout.addWidget(empty)

        for entry in entries:
            spec = entry.spec

            check = QCheckBox(
                f"{spec.name}  ({spec.id})", panel
            )
            check.setObjectName(
                f"extensionManagerCheck_{spec.id}"
            )
            check.setChecked(entry.enabled)
            layout.addWidget(check)

            description = QLabel(spec.description, panel)
            description.setTextFormat(Qt.PlainText)
            description.setWordWrap(True)
            description.setStyleSheet(
                "color: #AFC3D6; padding-left: 24px;"
            )
            layout.addWidget(description)

            checks[spec.id] = check

        layout.addStretch(1)

        # QScrollArea owns and replaces the previous content widget.
        self._checks = checks
        self.local_scroll.setWidget(panel)

    def reload_local(self):
        self._local_ready = False
        self.save_button.setEnabled(False)

        try:
            entries = list_entries(self.project_id)
        except Exception as exc:
            self._render_entries(())
            self._set_message(
                f"拡張機能一覧を読み込めません: {exc}",
                error=True,
            )
            return False

        self._render_entries(entries)
        self._local_ready = True
        self.save_button.setEnabled(bool(entries))
        self._set_message(
            f"登録済みの拡張機能: {len(entries)}件"
        )
        return True

    def save_enabled(self):
        if not self._local_ready:
            return

        selected = [
            identifier
            for identifier, checkbox in self._checks.items()
            if checkbox.isChecked()
        ]

        try:
            set_enabled(self.project_id, selected)
        except Exception as exc:
            self._set_message(
                f"有効化設定を保存できません: {exc}",
                error=True,
            )
            return

        self.changesSaved.emit()

        if self.reload_local():
            self._set_message(
                "有効化設定を保存しました。"
                "拡張機能の実行やインストールは行っていません。"
            )

    def review_remote(self):
        self._reviewed = None
        self.approve_button.setEnabled(False)
        self.review_area.clear()

        try:
            reviewed = fetch_project_manifest(self.project_id)
        except Exception as exc:
            self._set_message(
                f"GitHubの確認に失敗しました: {exc}",
                error=True,
            )
            return

        if not reviewed.found:
            self.review_area.setPlainText(
                "GitHubに拡張機能の定義ファイルがありません。\n"
                f"取得元: {reviewed.repository}\n"
                f"ブランチ: {reviewed.branch}"
            )
            self._set_message(
                "承認できる拡張機能定義がありません。"
            )
            return

        lines = [
            f"取得元: {reviewed.repository}",
            f"ブランチ: {reviewed.branch}",
            f"SHA-256: {reviewed.sha256}",
            f"登録候補: {len(reviewed.extensions)}件",
            "",
        ]

        for spec in reviewed.extensions:
            requirements = ", ".join(spec.requires) or "なし"
            lines.extend([
                f"■ {spec.name}",
                f"  ID: {spec.id}",
                f"  種類: {spec.kind}",
                f"  説明: {spec.description}",
                f"  必要な環境: {requirements}",
                "",
            ])

        self.review_area.setPlainText("\n".join(lines))
        self._reviewed = reviewed
        self.approve_button.setEnabled(True)

        self._set_message(
            "内容を確認してください。"
            "この操作ではまだ取り込みません。"
        )

    def _confirm_approval(self, reviewed):
        confirmation = QMessageBox(self)
        confirmation.setWindowTitle("拡張機能の承認")
        confirmation.setTextFormat(Qt.PlainText)
        confirmation.setText(
            "以下の拡張機能定義を取り込みますか？\n\n"
            f"取得元: {reviewed.repository}\n"
            f"ブランチ: {reviewed.branch}\n"
            f"候補: {len(reviewed.extensions)}件\n\n"
            "承認時にGitHubから再取得して照合します。\n"
            "既存の異なる設定は上書きしません。\n"
            "取り込んでも自動的には有効化されません。"
        )
        confirmation.setStandardButtons(
            QMessageBox.Yes | QMessageBox.No
        )
        confirmation.setDefaultButton(QMessageBox.No)

        return confirmation.exec() == QMessageBox.Yes

    def approve_reviewed(self):
        reviewed = self._reviewed

        if reviewed is None:
            return

        if not self._confirm_approval(reviewed):
            self._set_message("承認をキャンセルしました。")
            return

        try:
            result = approve_manifest(self.project_id, reviewed)
        except Exception as exc:
            self._reviewed = None
            self.approve_button.setEnabled(False)
            self._set_message(
                f"取り込みを中止しました: {exc}",
                error=True,
            )
            return

        self._reviewed = None
        self.approve_button.setEnabled(False)
        self.changesSaved.emit()

        if self.reload_local():
            if result == "unchanged":
                self._set_message(
                    "既存の承認済み設定と一致しています。"
                )
            else:
                self._set_message(
                    "拡張機能の定義を取り込みました。"
                    "有効化は別途設定してください。"
                )
