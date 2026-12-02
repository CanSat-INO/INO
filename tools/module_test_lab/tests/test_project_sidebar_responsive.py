import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout
)

from project_sidebar import (
    ProjectSidebar, ElidedFeatureButton
)
from project_sidebar_responsive import (
    SidebarResponsiveController,
)


class SidebarResponsiveTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = QMainWindow()
        central = QWidget()
        layout = QHBoxLayout(central)

        self.sidebar = ProjectSidebar()
        layout.addWidget(self.sidebar)
        layout.addStretch()

        self.window.setCentralWidget(central)
        self.window.resize(1200, 700)

        self.controller = SidebarResponsiveController(
            self.window, self.sidebar
        )

        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_wide_window_expanded(self):
        self.assertFalse(self.sidebar.is_collapsed())

    def test_narrow_window_collapses(self):
        self.window.resize(880, 700)
        self.app.processEvents()

        self.assertTrue(self.sidebar.is_collapsed())

    def test_wide_window_restores_auto_collapse(self):
        self.window.resize(880, 700)
        self.app.processEvents()

        self.window.resize(1200, 700)
        self.app.processEvents()

        self.assertFalse(self.sidebar.is_collapsed())

    def test_manual_expansion_is_preserved(self):
        self.window.resize(880, 700)
        self.app.processEvents()

        self.sidebar.toggle.click()
        self.app.processEvents()

        self.assertFalse(self.sidebar.is_collapsed())

        self.window.resize(860, 700)
        self.app.processEvents()

        self.assertFalse(self.sidebar.is_collapsed())

    def test_manual_collapse_is_preserved(self):
        self.sidebar.toggle.click()
        self.app.processEvents()

        self.assertTrue(self.sidebar.is_collapsed())

        self.window.resize(1150, 700)
        self.app.processEvents()

        self.assertTrue(self.sidebar.is_collapsed())

    def test_long_label_is_elided(self):
        title = (
            "とても長いセンサー実験とシミュレーションの"
            "比較解析機能"
        )

        button = ElidedFeatureButton(title)
        button.setFixedWidth(130)
        button.show()
        self.app.processEvents()

        try:
            self.assertEqual(button.toolTip(), title)
            self.assertNotEqual(button.text(), title)
            self.assertIn("…", button.text())
        finally:
            button.close()


if __name__ == "__main__":
    unittest.main()
