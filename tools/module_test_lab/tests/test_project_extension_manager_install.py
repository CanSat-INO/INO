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

from PySide6.QtCore import (
    QCoreApplication, QEvent, Signal,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMainWindow,
    QVBoxLayout,
    QWidget,
    QLabel,
)

from project_sidebar import ProjectSidebar
from project_extension_sidebar import (
    install_extension_section,
    refresh_extension_section,
)
from project_extension_manager_install import (
    install_extension_manager_action,
)


def entry(identifier, name):
    spec = SimpleNamespace(
        id=identifier,
        name=name,
        kind="tool",
        description=f"{name}の説明",
        requires=(),
    )
    return SimpleNamespace(
        spec=spec,
        enabled=True,
    )


class ExtensionManagerInstallTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.host = QMainWindow()
        root = QWidget()
        self.host.setCentralWidget(root)

        self.layout = QVBoxLayout(root)

        self.sidebar = ProjectSidebar()
        self.sidebar.set_features((
            (0, "センサー実験・ログ解析"),
        ))
        self.layout.addWidget(self.sidebar)

        self.host.project_sidebar = self.sidebar

    def tearDown(self):
        self.host.close()
        self.host.deleteLater()

        self.app.processEvents()
        QCoreApplication.sendPostedEvents(
            None, QEvent.DeferredDelete
        )
        self.app.processEvents()

    def extension_item(self, identifier):
        return self.sidebar.findChild(
            QLabel,
            f"projectExtensionItem_{identifier}",
        )

    def test_manager_button_is_added(self):
        button = install_extension_manager_action(
            self.host, self.layout, "project-ino"
        )

        self.assertEqual(
            button.objectName(),
            "projectExtensionManage",
        )
        self.assertIs(
            self.host.project_extension_manager_button,
            button,
        )

    def test_no_project_has_no_manager_button(self):
        button = install_extension_manager_action(
            self.host, self.layout, None
        )

        self.assertIsNone(button)

    def test_manager_does_not_open_automatically(self):
        with patch(
            "project_extension_manager_install.ExtensionManagerDialog"
        ) as manager:
            install_extension_manager_action(
                self.host, self.layout, "project-ino"
            )

            manager.assert_not_called()

    def test_refresh_replaces_extension_entries(self):
        with patch(
            "project_extension_sidebar.list_entries",
            return_value=(entry("ros2", "ROS 2"),),
        ):
            install_extension_section(
                self.sidebar, "project-ino"
            )

        self.assertIsNotNone(
            self.extension_item("ros2")
        )

        with patch(
            "project_extension_sidebar.list_entries",
            return_value=(entry("gazebo", "Gazebo"),),
        ):
            refresh_extension_section(
                self.sidebar, "project-ino"
            )

        self.app.processEvents()
        QCoreApplication.sendPostedEvents(
            None, QEvent.DeferredDelete
        )

        self.assertIsNone(
            self.extension_item("ros2")
        )
        self.assertIsNotNone(
            self.extension_item("gazebo")
        )

        # Standard navigation remains intact.
        self.assertIsNotNone(
            self.sidebar.scroll.widget()
        )

    def test_manager_save_refreshes_sidebar(self):
        class FakeDialog(QDialog):
            changesSaved = Signal()

            def __init__(self, project_id, parent=None):
                super().__init__(parent)
                self.project_id = project_id

            def exec(self):
                self.changesSaved.emit()
                return QDialog.Accepted

        with patch(
            "project_extension_sidebar.list_entries",
            return_value=(entry("ros2", "ROS 2"),),
        ):
            install_extension_section(
                self.sidebar, "project-ino"
            )

        with (
            patch(
                "project_extension_manager_install.ExtensionManagerDialog",
                FakeDialog,
            ),
            patch(
                "project_extension_sidebar.list_entries",
                return_value=(entry("gazebo", "Gazebo"),),
            ) as registry,
        ):
            button = install_extension_manager_action(
                self.host,
                self.layout,
                "project-ino",
            )

            button.click()
            self.app.processEvents()

            registry.assert_called_with("project-ino")

        QCoreApplication.sendPostedEvents(
            None, QEvent.DeferredDelete
        )
        self.app.processEvents()

        self.assertIsNone(
            self.extension_item("ros2")
        )
        self.assertIsNotNone(
            self.extension_item("gazebo")
        )


if __name__ == "__main__":
    unittest.main()
