"""Attach the project sidebar without recreating existing tabs."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget, QHBoxLayout
from project_sidebar import ProjectSidebar


def install_project_sidebar(window):
    if getattr(window, "project_sidebar", None) is not None:
        raise RuntimeError("サイドパネルは既に設置されています")

    nav = window.navigation
    root = window.centralWidget()
    outer = root.layout()

    if outer is None:
        raise RuntimeError("メインレイアウトがありません")

    position = outer.indexOf(nav)
    if position < 0:
        raise RuntimeError("既存ナビゲーションが見つかりません")

    sidebar = ProjectSidebar()
    sidebar.set_features(nav._items())

    # Show only extensions enabled for the active project.
    # No remote fetch or extension execution occurs here.
    from project_store import active_id
    from project_extension_sidebar import install_extension_section
    install_extension_section(sidebar, active_id())

    sidebar.homeRequested.connect(nav.show_home)
    sidebar.allRequested.connect(nav.show_all_features)
    sidebar.featureRequested.connect(nav.open_named_tab)

    def sync_selection():
        current = nav.stack.currentWidget()

        if current is getattr(nav, "project_home", None):
            sidebar.set_current_page("home")

        elif current is nav.home:
            page = (
                "all"
                if nav.page_title.text() == "すべての機能"
                else "home"
            )
            sidebar.set_current_page(page)

        elif current is getattr(nav, "tabs_page", nav.tabs):
            index = nav.tabs.currentIndex()

            if index >= 0:
                sidebar.set_current_page(
                    "feature",
                    nav.tabs.tabText(index),
                )
            else:
                sidebar.set_current_page("all")

    def schedule_sync(*_):
        QTimer.singleShot(0, sync_selection)
    nav.pageChanged.connect(schedule_sync)

    # Latest main uses Qt's native navigation signals.
    nav.stack.currentChanged.connect(schedule_sync)
    nav.tabs.currentChanged.connect(schedule_sync)

    # Also synchronize when the current stack page does not change.
    sidebar.homeRequested.connect(schedule_sync)
    sidebar.allRequested.connect(schedule_sync)
    sidebar.featureRequested.connect(schedule_sync)
    nav.home_button.clicked.connect(schedule_sync)

    schedule_sync()

    container = QWidget(root)
    container.setObjectName("projectSidebarContainer")

    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)

    # Reparent the existing widget, never reconstruct it.
    outer.removeWidget(nav)
    row.addWidget(sidebar)
    row.addWidget(nav, 1)
    outer.insertWidget(position, container, 1)

    window.project_sidebar = sidebar
    window.project_sidebar_container = container

    # Project mode uses the sidebar for Home and All Features.
    # Keep the original controls and their connections intact.
    nav.menu_button.hide()
    nav.home_button.hide()

    from project_sidebar_responsive import (
        SidebarResponsiveController,
    )
    window.project_sidebar_responsive = (
        SidebarResponsiveController(window, sidebar)
    )

    return sidebar
