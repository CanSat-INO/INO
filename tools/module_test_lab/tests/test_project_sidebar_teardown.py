import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QMainWindow

from project_sidebar import ProjectSidebar
from project_sidebar_responsive import (
    SidebarResponsiveController,
)


class SidebarTeardownTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = QMainWindow()
        self.sidebar = ProjectSidebar()
        self.window.setCentralWidget(self.sidebar)

        self.controller = SidebarResponsiveController(
            self.window, self.sidebar
        )

        self.window.resize(1200, 700)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_missing_window_attribute_is_safe(self):
        window = self.controller.window
        del self.controller.window

        try:
            result = self.controller.eventFilter(
                window, QEvent(QEvent.Resize)
            )
            self.assertFalse(result)
        finally:
            self.controller.window = window

    def test_missing_sidebar_attribute_is_safe(self):
        sidebar = self.controller.sidebar
        del self.controller.sidebar

        try:
            result = self.controller.eventFilter(
                self.window, QEvent(QEvent.Resize)
            )
            self.assertFalse(result)
        finally:
            self.controller.sidebar = sidebar


if __name__ == "__main__":
    unittest.main()
