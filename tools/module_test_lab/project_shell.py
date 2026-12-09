"""Purpose-based project dashboard over the existing real Test Lab screens."""
from __future__ import annotations
import os
from PySide6.QtCore import Qt, QEvent, QTimer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QBoxLayout, QGridLayout, QGroupBox, QLabel, QPushButton, QScrollArea, QMessageBox
import project_store as store
import records
from project_theme import apply_space_theme


class ProjectDashboard(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget(); scroll.setWidget(body)
        root = QVBoxLayout(body); root.setSpacing(14)
        start = QGroupBox('実験ワークスペース')
        row = QBoxLayout(QBoxLayout.LeftToRight, start)
        self._workspace_actions = row
        label = QLabel('共通情報・CSV確認・解析・記録'); label.setWordWrap(True)
        row.addWidget(label, 1)
        button = QPushButton('＋ 新しい実験')
        button.setObjectName('projectStartExperiment')
        button.setProperty('v13Role', 'primary')
        button.clicked.connect(host.navigation._open_workflow)
        row.addWidget(button)
        root.addWidget(start)
        self._share_actions = None
        if store.active_id():
            share_row = QBoxLayout(QBoxLayout.LeftToRight)
            self._share_actions = share_row
            share_note = QLabel('メンバーへ同じプロジェクトを渡す')
            share_note.setWordWrap(True)
            share_row.addWidget(share_note, 1)
            share = QPushButton('プロジェクトを共有…')
            share.setObjectName('projectShareCurrent')
            share.clicked.connect(self.share_project)
            share_row.addWidget(share)
            root.addLayout(share_row)
            from project_auto_gui import AutoPanel
            auto_panel=AutoPanel(host)
            from project_storage_gui import PackagesPanel,configure
            host.project_packages=PackagesPanel(host)
            settings=QPushButton('共有設定（年度・班／GitHub／ZIPの場所）…')
            settings.setObjectName('projectStorageSettings');settings.clicked.connect(lambda:configure(host))
            root.addWidget(settings)

            # Manage extensions for the active project only.
            from project_extension_manager_install import (
                install_extension_manager_action,
            )
            install_extension_manager_action(
                host, root, store.active_id()
            )

            public_consent = QPushButton('Public共有への同意…')
            public_consent.clicked.connect(self.confirm_public_consent)
            root.addWidget(public_consent)
        roles = QGroupBox('担当別の入口')
        role_grid = QGridLayout(roles)
        role_entries = (
            ('Main：高速数値試験', '高速数値試験'),
            ('Drive：C++個別試験', 'Main・CAM・Drive C++個別試験'),
            ('Camera：カメラ試験', 'Gazebo カメラ試験'),
            ('Vision：カメラ・点群', 'Gazebo カメラ試験'),
            ('地上局：仮想センサー', '自律走行・降下・SIL'),
            ('統合試験：仮想通信', 'Main・CAM・Drive 仮想通信検証（v18）'),
        )
        test_button = QPushButton('担当コードをビルド・試験')
        test_button.clicked.connect(self.open_module_tests)
        role_grid.addWidget(test_button, 0, 0, 1, 2)
        for index, (label, target) in enumerate(role_entries):
            button = QPushButton(label)
            button.setObjectName(f'projectRole{index + 1}')
            button.setToolTip('担当別ガイドの手順と併せて使用します: docs/setup/TEAM_QUICKSTART.md')
            button.clicked.connect(lambda checked=False, name=target: host.navigation.open_named_tab(name))
            role_grid.addWidget(button, 1 + index // 2, index % 2)
        hint = QLabel('編集ファイル・起動方法・結果の見方は docs/setup/TEAM_QUICKSTART.md を参照してください。')
        hint.setWordWrap(True)
        role_grid.addWidget(hint, 4, 0, 1, 2)
        root.addWidget(roles)
        groups = (
            ('センサー・解析', (('センサーCSV解析', 'センサー実験・ログ解析'),)),
            ('実験・記録', (('実験台帳', '実験記録・コード版管理（v16）'), ('結果ダッシュボード', '結果ダッシュボード'),
                          ('リアルタイムモニター・SQLite 記録', 'リアルタイムモニター'))),
            ('シミュレーション', (('Gazebo 通し試験', 'Gazebo 通し試験'),
                             ('Gazebo カメラ試験', 'Gazebo カメラ試験'),
                             ('高速数値試験', '高速数値試験'),
                             ('フェーズ別ミッション', 'フェーズ別ミッション・仮想試験'),
                             ('仮想センサー・SIL', '自律走行・降下・SIL'),
                             ('竹崎フィールド', '竹崎フィールド'),
                             ('仮想通信', 'Main・CAM・Drive 仮想通信検証（v18）'),
                             ('C++ロジック検証', '着地・Drive・CAM・Main ロジック検証'))),
            ('比較・共有', (('時系列比較', '実験管理・仮想ログ比較（v19）'),
                          ('台帳・添付の品質点検', '共通基盤・全体品質チェック（v21）'))),
        )
        grid = QGridLayout()
        self._route_grid = grid
        self._route_cards = []
        self._route_columns = 2
        for index, (title, targets) in enumerate(groups):
            group = QGroupBox(title)
            column = QVBoxLayout(group)
            for position, (label, target) in enumerate(targets):
                button = QPushButton(label)
                if position == 0:
                    button.setObjectName(f'projectQuick{index + 1}')
                button.clicked.connect(lambda checked=False, name=target: host.navigation.open_named_tab(name))
                column.addWidget(button)
            column.addStretch(1)
            self._route_cards.append(group)
            grid.addWidget(group, index // 2, index % 2)
        grid.setColumnStretch(0, 1); grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        self._route_viewport = scroll.viewport()
        self._route_viewport.installEventFilter(self)
        summary_box = QGroupBox('実験記録サマリー')
        summary_box.setObjectName('projectExperimentSummary')
        summary_box.setStyleSheet('''
            QGroupBox#projectExperimentSummary {
                background: #101E30;
                color: #DCEBF7;
                border: 1px solid #37516B;
                border-radius: 10px;
                margin-top: 14px;
                font-weight: 700;
            }
            QGroupBox#projectExperimentSummary::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }
        ''')
        summary_layout = QVBoxLayout(summary_box)
        summary_layout.setContentsMargins(12, 14, 12, 10)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setObjectName('v13ExperimentStatus')
        self.summary.setStyleSheet('''
            QLabel#v13ExperimentStatus {
                color: #DFEAF5;
                background: transparent;
                border: none;
                font-size: 14px;
                padding: 6px 2px;
            }
        ''')

        summary_layout.addWidget(self.summary)
        root.addWidget(summary_box)
        all_features = QPushButton('すべての機能・検索を開く')
        all_features.clicked.connect(host.navigation.show_all_features)
        root.addWidget(all_features)
        if store.active_id():
            root.addWidget(auto_panel)
            root.addWidget(host.project_packages)
        root.addStretch(1)
        self.refresh()
        self._reflow_route_cards()
        self._reflow_workspace_actions()

    def open_module_tests(self):
        from module_test_dialog import ModuleTestDialog
        dialog = ModuleTestDialog(self)
        dialog.exec()
        dialog.deleteLater()

    @staticmethod
    def route_column_count(width):
        return 1 if width < 720 else 2

    def eventFilter(self, watched, event):
        if (
            watched is getattr(self, "_route_viewport", None)
            and event.type() == QEvent.Resize
        ):
            self._reflow_route_cards()
            self._reflow_workspace_actions()
        return super().eventFilter(watched, event)

    def _reflow_route_cards(self):
        columns = self.route_column_count(
            self._route_viewport.width()
        )
        if columns == self._route_columns:
            return

        self._route_columns = columns

        # ボタンとグループを再生成せず位置だけ変更
        for card in self._route_cards:
            self._route_grid.removeWidget(card)

        for index, card in enumerate(self._route_cards):
            self._route_grid.addWidget(
                card,
                index // columns,
                index % columns
            )

        self._route_grid.setColumnStretch(0, 1)
        self._route_grid.setColumnStretch(
            1, 1 if columns == 2 else 0
        )

    def _reflow_workspace_actions(self):
        width = self._route_viewport.width()
        direction = (
            QBoxLayout.TopToBottom
            if width < 720
            else QBoxLayout.LeftToRight
        )

        layouts = (
            self._workspace_actions,
            self._share_actions,
        )

        for layout in layouts:
            if layout is not None and layout.direction() != direction:
                layout.setDirection(direction)

    def confirm_public_consent(self):
        from project_settings import current_destination, grant_public_consent
        project_id = store.active_id()
        try:
            repo, branch = current_destination()
            project = store.read_project(project_id)
            answer = QMessageBox.question(
                self, 'Public共有への同意',
                f'プロジェクト「{project.name}」の公開先は {repo} / {branch} です。\n'
                'プロジェクト情報、現在および今後の実験記録、GitHub添付と共有ZIPの参照情報が'
                'インターネット上に公開される可能性があります。\n'
                '同意を記録しますか？ この操作では送信や自動共有の開始は行いません。',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                grant_public_consent(project_id, repo, branch)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, '公開同意を保存できません', str(exc))

    def share_project(self):
        from project_share_dialogs import export_project
        project_id = store.active_id()
        if project_id:
            export_project(self, project_id)

    def refresh(self):
        try:
            items = records.load_records()
            success = sum(item.get('status') == '成功' for item in items)
            failure = sum(item.get('status') == '失敗' for item in items)
            self.summary.setText(f'このプロジェクトの記録：{len(items)}件 ｜ 成功 {success} ｜ 失敗 {failure} ｜ 未判定 {len(items)-success-failure}')
        except (ValueError, OSError, TypeError, KeyError) as exc:
            self.summary.setText('台帳を確認してください：' + str(exc))


def install_project_shell(window):
    nav = window.navigation
    title = store.project_title()
    window.setWindowTitle('CanSat Simulation | ' + title)
    heading = window.findChild(QLabel, 'moduleLabTitle')
    heading.setText('CanSat Simulation')
    info = window.findChild(QLabel, 'moduleLabSubtitle')
    info.setTextFormat(Qt.PlainText)
    def update_connection_status():
        sim_active = any(tab.active() for tab in (
            window.camera_sim_tab, window.mission_sim_tab, window.takezaki_field_tab, window.hybrid_trial_tab))
        auto = getattr(window, 'project_auto', None)
        network_busy = getattr(window, '_sync_worker', None) is not None or (
            auto is not None and getattr(auto, 'worker', None) is not None)
        info.setText('プロジェクト：' + title
                     + (' ｜ ROS/Gazebo試験中' if sim_active else ' ｜ シミュレーション待機')
                     + (' ｜ GitHub通信中' if network_busy else ' ｜ GitHub通信なし')
                     + (' ｜ 確認用・一時データ' if os.environ.get('CANSAT_LAB_PREVIEW') == '1' else ''))

    connection_status = QTimer(window)
    connection_status.timeout.connect(update_connection_status)
    connection_status.start(1000)
    update_connection_status()
    info.setWordWrap(True)
    switch = QPushButton('プロジェクト切替')
    switch.setObjectName('projectSwitch')
    switch.clicked.connect(window.close)  # Existing close confirmation protects unsaved input.
    nav.header_frame.layout().insertWidget(2, switch)
    window.project_dashboard = ProjectDashboard(window)
    nav.project_home = window.project_dashboard
    nav.stack.addWidget(nav.project_home)
    # Keep large legacy forms scrollable instead of forcing the whole window taller.
    nav.stack.removeWidget(nav.tabs)
    tabs_page = QScrollArea()
    tabs_page.setWidgetResizable(True)
    tabs_page.setWidget(nav.tabs)
    # Refresh scroll ranges immediately when the current page's size hint changes.
    nav.tabs.currentChanged.connect(lambda index: tabs_page.setWidgetResizable(True))
    nav.tabs_page = tabs_page
    nav.stack.addWidget(tabs_page)
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QActionGroup

    preferences = QSettings("CanSat-INO", "Lab")
    theme_menu = window.menuBar().addMenu("表示")
    themes = QActionGroup(window)
    chosen = preferences.value("theme", "dark", type=str)
    if chosen not in ("dark", "light"):
        chosen = "dark"

    def select_theme(key):
        apply_space_theme(window, dark=key == "dark")
        preferences.setValue("theme", key)

    for key, label in (("light", "ライト"), ("dark", "ダーク")):
        action = theme_menu.addAction(label)
        themes.addAction(action)
        action.setCheckable(True)
        action.setChecked(key == chosen)
        action.triggered.connect(lambda _checked=False, value=key: select_theme(value))
    apply_space_theme(window, dark=chosen == "dark")

    # Keep the existing pages; add project navigation around them.
    from project_sidebar_install import install_project_sidebar
    install_project_sidebar(window)

    nav.show_home()
    window.statusBar().showMessage('保存先：' + str(records.DATA_DIR) + ' ｜ プロジェクト切替時は未保存入力を確認してください')

    if store.active_id():
        from project_status_gui import ProjectStatusStrip
        window.project_status_strip = ProjectStatusStrip(window)
