import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QLabel, QLineEdit, QPushButton
)

from module_navigation import ModuleNavigation
from project_sidebar_install import install_project_sidebar


class SidebarInstallTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = QMainWindow()

        root = QWidget()
        self.window.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.addWidget(QLabel("Test Lab"))

        self.nav = ModuleNavigation(self.window)
        self.window.navigation = self.nav
        outer.addWidget(self.nav, 1)

        self.page = QWidget()
        layout = QVBoxLayout(self.page)

        self.input = QLineEdit()
        self.input.setText("未保存の実験入力")
        layout.addWidget(self.input)

        self.nav.tabs.addTab(
            self.page, "センサー実験・ログ解析"
        )

        self.sidebar = install_project_sidebar(self.window)

        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_existing_widgets_preserved(self):
        self.assertIs(
            self.window.navigation, self.nav
        )
        self.assertIs(
            self.nav.tabs.widget(0), self.page
        )
        self.assertEqual(
            self.input.text(), "未保存の実験入力"
        )

    def test_sidebar_navigation(self):
        button = self.sidebar.findChild(
            QPushButton, "projectSidebarFeature0"
        )
        self.assertIsNotNone(button)

        button.click()
        self.app.processEvents()

        self.assertIs(
            self.nav.tabs.currentWidget(), self.page
        )

    def test_home_and_all_navigation(self):
        self.sidebar.all_button.click()
        self.assertIs(
            self.nav.stack.currentWidget(), self.nav.home
        )

        self.sidebar.home_button.click()
        self.assertEqual(
            self.nav.page_title.text(), "ホーム"
        )

    def test_collapse_preserves_input(self):
        self.sidebar.set_collapsed(True)
        self.sidebar.set_collapsed(False)

        self.assertEqual(
            self.input.text(), "未保存の実験入力"
        )
        self.assertIs(
            self.nav.tabs.widget(0), self.page
        )

    def test_duplicate_install_rejected(self):
        with self.assertRaises(RuntimeError):
            install_project_sidebar(self.window)

    def test_project_shell_has_install_hook(self):
        source = (
            APP / "project_shell.py"
        ).read_text(encoding="utf-8")

        self.assertIn(
            "install_project_sidebar(window)",
            source
        )


if __name__ == "__main__":
    unittest.main()
