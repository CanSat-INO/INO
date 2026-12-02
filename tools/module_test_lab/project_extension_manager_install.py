"""Connect the project extension manager to the project home."""

from PySide6.QtWidgets import QPushButton

from project_extension_manager_gui import ExtensionManagerDialog
from project_extension_sidebar import refresh_extension_section


def install_extension_manager_action(host, layout, project_id):
    """Add the manager action without changing existing navigation."""

    if not project_id:
        return None

    if getattr(host, "project_extension_manager_button", None) is not None:
        raise RuntimeError("拡張管理ボタンは既に設置されています")

    button = QPushButton("拡張機能を管理…")
    button.setObjectName("projectExtensionManage")
    button.setToolTip(
        "このプロジェクトの拡張機能を確認・承認・有効化します"
    )

    def open_manager():
        dialog = ExtensionManagerDialog(project_id, host)

        def update_sidebar():
            sidebar = getattr(host, "project_sidebar", None)

            if sidebar is not None:
                refresh_extension_section(
                    sidebar,
                    project_id,
                )

        dialog.changesSaved.connect(update_sidebar)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    button.clicked.connect(open_manager)

    layout.addWidget(button)
    host.project_extension_manager_button = button

    return button
