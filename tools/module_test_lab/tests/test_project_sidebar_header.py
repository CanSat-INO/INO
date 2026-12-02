import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
)

from module_navigation import ModuleNavigation
from project_sidebar_install import install_project_sidebar


class SidebarHeaderTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = QMainWindow()

        root = QWidget()
        self.window.setCentralWidget(root)

        layout = QVBoxLayout(root)

        self.nav = ModuleNavigation(self.window)
        self.window.navigation = self.nav
        layout.addWidget(self.nav)

        self.nav.tabs.addTab(
            QWidget(),
            "センサー実験・ログ解析",
        )

        self.sidebar = install_project_sidebar(self.window)

        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_duplicate_header_buttons_hidden(self):
        self.assertTrue(self.nav.menu_button.isHidden())
        self.assertTrue(self.nav.home_button.isHidden())

        # The current page title remains available.
        self.assertTrue(self.nav.page_title.isVisible())

    def test_collapsed_sidebar_keeps_navigation(self):
        self.sidebar.set_collapsed(True)
        self.app.processEvents()

        self.sidebar.all_button.click()
        self.app.processEvents()

        self.assertEqual(
            self.nav.page_title.text(),
            "すべての機能",
        )

        self.assertTrue(self.sidebar.all_button.isChecked())

        self.sidebar.home_button.click()
        self.app.processEvents()

        self.assertEqual(
            self.nav.page_title.text(),
            "ホーム",
        )

        self.assertTrue(self.sidebar.home_button.isChecked())


if __name__ == "__main__":
    unittest.main()
