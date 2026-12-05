"""Collapsible, project-aware navigation sidebar.

This widget does not modify existing tabs or execute extensions.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy
)

from navigation_feature_groups import (
    FEATURE_GROUPS, feature_group_for
)



# Category accent, category background, feature background.
SIDEBAR_PALETTE = {
    "sensor": ("#2EC4B6", "#123D3D", "#132C34"),
    "code": ("#4D96FF", "#193B62", "#142B48"),
    "mission": ("#FFB84D", "#50361B", "#30291F"),
    "records": ("#C77DFF", "#3B285B", "#2A2540"),
    "system": ("#8FA3B8", "#2B3A4A", "#1E2A39"),
    "other": ("#AFC3D6", "#293849", "#1C2939"),
}

class ElidedFeatureButton(QPushButton):
    """Show shortened labels while preserving their full names."""

    def __init__(self, title, parent=None):
        super().__init__(title, parent)
        self.full_title = title
        self.setToolTip(title)

    def resizeEvent(self, event):
        super().resizeEvent(event)

        available = max(0, self.width() - 32)
        shortened = self.fontMetrics().elidedText(
            self.full_title, Qt.ElideRight, available
        )

        if self.text() != shortened:
            self.setText(shortened)


class ProjectSidebar(QWidget):
    homeRequested = Signal()
    allRequested = Signal()
    featureRequested = Signal(str)

    EXPANDED_WIDTH = 270
    COLLAPSED_WIDTH = 60

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("projectSidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._collapsed = False
        self._group_state = {}
        self._selected_page = "home"
        self._selected_title = None

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 8, 6, 8)
        root.setSpacing(8)

        header = QHBoxLayout()

        self.title = QLabel("CanSat-lab")
        self.title.setObjectName("projectSidebarTitle")

        self.toggle = QPushButton("☰")
        self.toggle.setObjectName("projectSidebarToggle")
        self.toggle.setFixedWidth(42)
        self.toggle.setToolTip("サイドパネルを開閉")
        self.toggle.clicked.connect(
            lambda: self.set_collapsed(not self._collapsed)
        )

        header.addWidget(self.toggle)
        header.addWidget(self.title, 1)
        header.addStretch(1)
        root.addLayout(header)

        self.home_button = QPushButton("⌂  ホーム")
        self.home_button.setObjectName("projectSidebarHome")
        self.home_button.clicked.connect(self.homeRequested.emit)
        self.home_button.setToolTip("ホームへ戻る")
        root.addWidget(self.home_button)

        self.all_button = QPushButton("すべての機能")
        self.all_button.setObjectName("projectSidebarAll")
        self.all_button.clicked.connect(self.allRequested.emit)
        self.all_button.setToolTip("すべての機能を表示")
        root.addWidget(self.all_button)

        for button in (self.home_button, self.all_button):
            button.setCheckable(True)
            button.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    padding: 8px;
                    color: #DCEBF7;
                    background: #182D45;
                    border: 1px solid #37516B;
                    border-radius: 6px;
                }
                QPushButton:checked {
                    background: #285877;
                    color: #FFFFFF;
                    border-left: 4px solid #7BDFF4;
                    font-weight: 700;
                }
            """)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("projectSidebarScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff
        )
        root.addWidget(self.scroll, 1)
        self.scroll.viewport().setStyleSheet(
            "background-color: #101E30;"
        )
        self._collapsed_spacer = QWidget(self)
        self._collapsed_spacer.setSizePolicy(
            QSizePolicy.Preferred, QSizePolicy.Expanding
        )
        root.addWidget(self._collapsed_spacer, 1)

        self.setStyleSheet("""
            QWidget#projectSidebar {
                background: #101E30;
                border-right: 1px solid #37516B;
            }
            QPushButton {
                text-align: left;
                padding: 8px;
                color: #DCEBF7;
                background: #182D45;
                border: 1px solid #37516B;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: #244563;
            }
            QPushButton:focus {
                border: 2px solid #7BDFF4;
            }
            QLabel {
                color: #DCEBF7;
                font-weight: 600;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)

        self.set_features(())
        self.set_collapsed(False)
        self.set_current_page("home")

    def set_features(self, features):
        """Replace navigation entries without changing existing tabs."""

        features = tuple(features)

        body = QWidget()
        body.setObjectName("projectSidebarBody")
        body.setStyleSheet(
            "QWidget#projectSidebarBody { background-color: #101E30; }"
        )

        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        for key, label, _hint in FEATURE_GROUPS:
            entries = [
                (index, title)
                for index, title in features
                if feature_group_for(title) == key
            ]

            if not entries:
                continue

            group_button = QPushButton(
                f"▾  {label}"
            )
            group_button.setObjectName(
                "projectSidebarGroup" + key.capitalize()
            )
            group_button.setCheckable(True)
            group_button.setProperty("sidebarCategory", key)

            accent, group_bg, item_bg = SIDEBAR_PALETTE[key]

            group_button.setStyleSheet(f"""
                QPushButton {{
                    text-align: left;
                    background-color: {group_bg};
                    color: #FFFFFF;
                    border: 1px solid #42546A;
                    border-left: 4px solid {accent};
                    border-radius: 6px;
                    padding: 9px 8px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: #29455F;
                }}
                QPushButton:checked {{
                    border-left: 4px solid {accent};
                }}
            """)

            content = QWidget()
            content.setObjectName(
                "projectSidebarGroupBody" + key.capitalize()
            )
            content.setStyleSheet(
                f"QWidget#{content.objectName()} "
                "{ background-color: #101E30; }"
            )
            content_layout = QVBoxLayout(content)
            content_layout.setContentsMargins(8, 0, 0, 0)
            content_layout.setSpacing(4)

            for index, title in entries:
                button = ElidedFeatureButton(title)
                button.setMinimumHeight(32)
                button.setObjectName(
                    f"projectSidebarFeature{index}"
                )
                button.setToolTip(title)
                button.setCheckable(True)
                button.setProperty("sidebarCategory", key)

                button.setStyleSheet(f"""
                    QPushButton {{
                        text-align: left;
                        background-color: {item_bg};
                        color: #DCEBF7;
                        border: 1px solid #344A60;
                        border-left: 3px solid {accent};
                        border-radius: 6px;
                        padding: 7px 8px;
                    }}
                    QPushButton:hover {{
                        background-color: #29445F;
                        color: #FFFFFF;
                    }}
                    QPushButton:checked {{
                        background-color: #285877;
                        color: #FFFFFF;
                        border: 1px solid {accent};
                        border-left: 5px solid {accent};
                        font-weight: 750;
                    }}
                    QPushButton:focus {{
                        border: 2px solid {accent};
                    }}
                """)
                button.setMinimumWidth(0)
                button.setSizePolicy(
                    QSizePolicy.Ignored,
                    QSizePolicy.Fixed,
                )
                button.clicked.connect(
                    lambda checked=False, name=title:
                    self.featureRequested.emit(name)
                )
                content_layout.addWidget(button)

            checked = self._group_state.get(key, False)
            group_button.setText(f"{'▾' if checked else '▸'}  {label}")
            group_button.setChecked(checked)
            content.setVisible(checked)

            group_button.toggled.connect(
                lambda value, widget=content, group=key, control=group_button, title=label:
                self._toggle_group(widget, group, value, control, title)
            )

            layout.addWidget(group_button)
            layout.addWidget(content)

        layout.addStretch(1)

        old = self.scroll.takeWidget()
        self.scroll.setWidget(body)

        if old is not None:
            old.deleteLater()

        self.set_current_page(
            self._selected_page, self._selected_title
        )

    def set_current_page(self, page, title=None):
        """Highlight the currently displayed page without opening it."""

        if page not in ("home", "all", "feature"):
            raise ValueError("不明な画面です")

        if page == "feature" and not isinstance(title, str):
            raise ValueError("機能名が必要です")

        changed = (page, title) != (self._selected_page, self._selected_title)
        self._selected_page = page
        self._selected_title = title

        self.home_button.setChecked(page == "home")
        self.all_button.setChecked(page == "all")

        body = self.scroll.widget()

        if body is not None:
            if changed and page == "feature":
                group = body.findChild(QPushButton, "projectSidebarGroup" + feature_group_for(title).capitalize())
                if group is not None:
                    group.setChecked(True)
            for button in body.findChildren(QPushButton):
                if button.objectName().startswith(
                    "projectSidebarFeature"
                ):
                    button.setChecked(
                        page == "feature"
                        and button.toolTip() == title
                    )

    def _toggle_group(self, widget, key, checked, button, title):
        button.setText(f"{'▾' if checked else '▸'}  {title}")
        self._group_state[key] = checked
        widget.setVisible(checked)

    def set_collapsed(self, collapsed):
        self._collapsed = bool(collapsed)

        self.title.setVisible(not self._collapsed)
        self.scroll.setVisible(not self._collapsed)
        self._collapsed_spacer.setVisible(self._collapsed)

        self.home_button.setText(
            "⌂" if self._collapsed else "⌂  ホーム"
        )
        self.all_button.setText(
            "☷" if self._collapsed else "すべての機能"
        )

        self.setFixedWidth(
            self.COLLAPSED_WIDTH
            if self._collapsed
            else self.EXPANDED_WIDTH
        )

    def is_collapsed(self):
        return self._collapsed
