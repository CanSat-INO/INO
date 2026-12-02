"""Read-only, project-scoped extension list for the sidebar."""

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from project_extension_registry import list_entries


def visible_extensions(project_id):
    """Return only locally registered and enabled extensions."""

    if not project_id:
        return ()

    entries = list_entries(project_id)

    return tuple(
        entry.spec
        for entry in entries
        if entry.enabled
    )


def install_extension_section(sidebar, project_id):
    """Add a display-only extension section to an existing sidebar."""

    if getattr(sidebar, "project_extension_section", None) is not None:
        raise RuntimeError("拡張機能欄は既に設置されています")

    sidebar.project_extension_project_id = project_id
    sidebar.project_extension_error = None

    if not project_id:
        return None

    try:
        specs = visible_extensions(project_id)
    except (ValueError, OSError) as exc:
        # An invalid registry must never enable or execute extensions.
        sidebar.project_extension_error = str(exc)
        specs = ()
        error = True
    else:
        error = False

    if not specs and not error:
        return None

    body = sidebar.scroll.widget()
    if body is None or body.layout() is None:
        raise RuntimeError("サイドパネルの表示領域がありません")

    panel = QWidget(body)
    panel.setObjectName("projectSidebarExtensions")

    layout = QVBoxLayout(panel)
    layout.setContentsMargins(8, 10, 8, 10)
    layout.setSpacing(6)

    heading = QLabel("◇  プロジェクト拡張", panel)
    heading.setObjectName("projectSidebarExtensionsTitle")
    heading.setTextFormat(Qt.PlainText)
    layout.addWidget(heading)

    if error:
        message = QLabel(
            "拡張設定を読み込めません。設定を確認してください。",
            panel,
        )
        message.setTextFormat(Qt.PlainText)
        message.setWordWrap(True)
        message.setProperty("extensionHint", True)
        layout.addWidget(message)

    else:
        for spec in specs:
            item = QLabel(f"◇  {spec.name}", panel)
            item.setObjectName(
                f"projectExtensionItem_{spec.id}"
            )
            item.setProperty("extensionItem", True)
            item.setTextFormat(Qt.PlainText)
            item.setWordWrap(True)

            description = escape(spec.description, quote=True)
            item.setToolTip(
                f"{description}"
                "<br><br>表示のみ。起動処理は未接続です。"
            )

            layout.addWidget(item)

        hint = QLabel(
            "表示のみ・起動機能は未接続",
            panel,
        )
        hint.setTextFormat(Qt.PlainText)
        hint.setProperty("extensionHint", True)
        layout.addWidget(hint)

    panel.setStyleSheet("""
        QWidget#projectSidebarExtensions {
            background-color: #17283D;
            border: 1px solid #39536B;
            border-left: 4px solid #7BDFF4;
            border-radius: 7px;
        }
        QLabel#projectSidebarExtensionsTitle {
            color: #A9EAF5;
            font-weight: 700;
            border: none;
            background: transparent;
        }
        QLabel[extensionItem="true"] {
            color: #FFFFFF;
            background-color: #25415A;
            border: 1px solid #3C5871;
            border-radius: 5px;
            padding: 8px;
        }
        QLabel[extensionHint="true"] {
            color: #AFC3D6;
            background: transparent;
            border: none;
            font-size: 11px;
        }
    """)

    body_layout = body.layout()

    # Place before a trailing stretch, when one exists.
    index = body_layout.count()

    if index:
        last = body_layout.itemAt(index - 1)
        if last is not None and last.spacerItem() is not None:
            index -= 1

    body_layout.insertWidget(index, panel)

    sidebar.project_extension_section = panel
    return panel


def refresh_extension_section(sidebar, project_id):
    """Refresh only the extension section, preserving standard tabs."""

    previous = getattr(
        sidebar,
        "project_extension_section",
        None,
    )

    if previous is not None:
        parent = previous.parentWidget()

        if parent is not None and parent.layout() is not None:
            parent.layout().removeWidget(previous)

        previous.hide()
        previous.deleteLater()
        sidebar.project_extension_section = None

    return install_extension_section(
        sidebar,
        project_id,
    )
