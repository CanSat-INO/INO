import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtWidgets import (
    QApplication, QPushButton, QMainWindow,
    QWidget, QVBoxLayout
)

from project_sidebar import ProjectSidebar
from module_navigation import ModuleNavigation
from project_sidebar_install import install_project_sidebar


class SidebarSelectionTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.sidebar = ProjectSidebar()
        self.sidebar.set_features((
            (0, "センサー実験・ログ解析"),
            (1, "PlatformIOコード検証"),
        ))
        self.sidebar.show()
        self.app.processEvents()

    def tearDown(self):
        self.sidebar.close()
        self.app.processEvents()

    def button(self, index):
        return self.sidebar.findChild(
            QPushButton, f"projectSidebarFeature{index}"
        )

    def test_home_selected_initially(self):
        self.assertTrue(self.sidebar.home_button.isChecked())
        self.assertFalse(self.sidebar.all_button.isChecked())

    def test_feature_highlighting(self):
        self.sidebar.set_current_page(
            "feature", "センサー実験・ログ解析"
        )
        self.assertTrue(self.button(0).isChecked())
        self.assertFalse(self.button(1).isChecked())

        self.sidebar.set_current_page(
            "feature", "PlatformIOコード検証"
        )
        self.assertFalse(self.button(0).isChecked())
        self.assertTrue(self.button(1).isChecked())

    def test_selection_survives_refresh(self):
        self.sidebar.set_current_page(
            "feature", "PlatformIOコード検証"
        )
        self.sidebar.set_features((
            (0, "センサー実験・ログ解析"),
            (1, "PlatformIOコード検証"),
        ))
        self.assertTrue(self.button(1).isChecked())

    def test_navigation_updates_selection(self):
        window = QMainWindow()
        root = QWidget()
        window.setCentralWidget(root)
        layout = QVBoxLayout(root)

        nav = ModuleNavigation(window)
        window.navigation = nav
        layout.addWidget(nav)

        nav.tabs.addTab(
            QWidget(), "センサー実験・ログ解析"
        )

        sidebar = install_project_sidebar(window)

        try:
            window.show()
            self.app.processEvents()

            nav.open_tab(0)
            self.app.processEvents()

            button = sidebar.findChild(
                QPushButton, "projectSidebarFeature0"
            )
            self.assertTrue(button.isChecked())

            nav.show_all_features()
            self.app.processEvents()
            self.assertTrue(sidebar.all_button.isChecked())

            nav.show_home()
            self.app.processEvents()
            self.assertTrue(sidebar.home_button.isChecked())

        finally:
            window.close()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
