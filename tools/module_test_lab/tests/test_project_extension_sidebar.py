import os
import sys
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtCore import Qt, QCoreApplication, QEvent
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from project_sidebar import ProjectSidebar
from project_extension_sidebar import (
    install_extension_section,
    visible_extensions,
)
from project_sidebar_install import install_project_sidebar
from module_navigation import ModuleNavigation


def entry(identifier, name, enabled=True):
    spec = SimpleNamespace(
        id=identifier,
        name=name,
        kind="tool",
        description=f"{name}の説明",
        requires=(),
    )
    return SimpleNamespace(
        spec=spec,
        enabled=enabled,
    )


class ProjectExtensionSidebarTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.sidebar = ProjectSidebar()
        self.sidebar.set_features((
            (0, "センサー実験・ログ解析"),
        ))

    def tearDown(self):
        # Destroy temporary widgets before QApplication shutdown.
        self.sidebar.close()
        self.sidebar.deleteLater()
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(
            None, QEvent.DeferredDelete
        )
        self.app.processEvents()

    def item(self, identifier):
        return self.sidebar.findChild(
            QLabel,
            f"projectExtensionItem_{identifier}",
        )

    def test_only_enabled_extensions_appear(self):
        with patch(
            "project_extension_sidebar.list_entries",
            return_value=(
                entry("ros2", "ROS 2", True),
                entry("gazebo", "Gazebo", False),
            ),
        ):
            install_extension_section(
                self.sidebar, "project-ino"
            )

        self.assertIsNotNone(self.item("ros2"))
        self.assertIsNone(self.item("gazebo"))

    def test_no_project_reads_no_registry(self):
        with patch(
            "project_extension_sidebar.list_entries"
        ) as mocked:
            result = install_extension_section(
                self.sidebar, None
            )

        self.assertIsNone(result)
        mocked.assert_not_called()

    def test_project_ids_are_separated(self):
        def project_entries(project_id):
            if project_id == "project-ino":
                return (entry("ros2", "ROS 2"),)
            if project_id == "project-regulus":
                return (entry("openrocket", "OpenRocket"),)
            return ()

        other_sidebar = ProjectSidebar()
        other_sidebar.set_features(())

        try:
            with patch(
                "project_extension_sidebar.list_entries",
                side_effect=project_entries,
            ):
                install_extension_section(
                    self.sidebar, "project-ino"
                )
                install_extension_section(
                    other_sidebar, "project-regulus"
                )

            self.assertIsNotNone(self.item("ros2"))
            self.assertIsNone(self.item("openrocket"))

            self.assertIsNotNone(
                other_sidebar.findChild(
                    QLabel,
                    "projectExtensionItem_openrocket",
                )
            )
            self.assertIsNone(
                other_sidebar.findChild(
                    QLabel,
                    "projectExtensionItem_ros2",
                )
            )
        finally:
            other_sidebar.close()
            other_sidebar.deleteLater()

            # Process deferred Qt deletion before QApplication shutdown.
            self.app.processEvents()
            QCoreApplication.sendPostedEvents(
                None, QEvent.DeferredDelete
            )
            self.app.processEvents()

    def test_invalid_registry_fails_closed(self):
        with patch(
            "project_extension_sidebar.list_entries",
            side_effect=ValueError("不正な設定"),
        ):
            install_extension_section(
                self.sidebar, "project-ino"
            )

        self.assertIsNone(self.item("ros2"))
        self.assertIsNotNone(
            self.sidebar.project_extension_error
        )

    def test_extension_names_are_plain_text(self):
        with patch(
            "project_extension_sidebar.list_entries",
            return_value=(
                entry("sample", "<b>Sample</b>"),
            ),
        ):
            install_extension_section(
                self.sidebar, "project-ino"
            )

        item = self.item("sample")
        self.assertIsNotNone(item)
        self.assertEqual(item.textFormat(), Qt.PlainText)
        self.assertIn("<b>Sample</b>", item.text())

    def test_existing_navigation_integration(self):
        window = QMainWindow()
        root = QWidget()
        window.setCentralWidget(root)

        layout = QVBoxLayout(root)
        nav = ModuleNavigation(window)
        window.navigation = nav
        layout.addWidget(nav)

        nav.tabs.addTab(
            QWidget(),
            "センサー実験・ログ解析",
        )

        try:
            with (
                patch(
                    "project_store.active_id",
                    return_value="project-ino",
                ),
                patch(
                    "project_extension_sidebar.list_entries",
                    return_value=(
                        entry("ros2", "ROS 2"),
                    ),
                ),
            ):
                sidebar = install_project_sidebar(window)

            self.assertIsNotNone(
                sidebar.findChild(
                    QLabel,
                    "projectExtensionItem_ros2",
                )
            )

            # Standard functionality must remain available.
            self.assertIs(nav, window.navigation)
            self.assertEqual(nav.tabs.count(), 1)

        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()
            QCoreApplication.sendPostedEvents(
                None, QEvent.DeferredDelete
            )
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
