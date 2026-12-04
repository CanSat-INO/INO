import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtWidgets import QApplication, QPushButton
from project_sidebar import ProjectSidebar


class SidebarTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.sidebar = ProjectSidebar()
        self.features = (
            (0, "センサー実験・ログ解析"),
            (1, "着地・Drive・CAM・Main ロジック検証"),
            (2, "フェーズ別ミッション・仮想試験"),
            (3, "実験記録・チーム共有"),
        )
        self.sidebar.set_features(self.features)
        self.sidebar.show()
        self.app.processEvents()

    def tearDown(self):
        self.sidebar.close()
        self.app.processEvents()

    def test_expanded_by_default(self):
        self.assertFalse(self.sidebar.is_collapsed())
        self.assertEqual(self.sidebar.width(), 270)

    def test_collapse_and_expand(self):
        self.sidebar.set_collapsed(True)
        self.assertTrue(self.sidebar.is_collapsed())
        self.assertEqual(self.sidebar.width(), 60)

        self.sidebar.set_collapsed(False)
        self.assertEqual(self.sidebar.width(), 270)

    def test_toggle_position_is_stable(self):
        from PySide6.QtCore import QPoint

        self.sidebar.resize(270, 700)
        self.app.processEvents()

        before = self.sidebar.toggle.mapTo(
            self.sidebar, QPoint(0, 0)
        )

        self.sidebar.set_collapsed(True)
        self.app.processEvents()

        after = self.sidebar.toggle.mapTo(
            self.sidebar, QPoint(0, 0)
        )

        self.assertEqual(
            (before.x(), before.y()),
            (after.x(), after.y()),
        )

    def test_categories_created(self):
        buttons = self.sidebar.findChildren(QPushButton)
        names = {item.objectName() for item in buttons}

        self.assertIn("projectSidebarGroupSensor", names)
        self.assertIn("projectSidebarGroupCode", names)
        self.assertIn("projectSidebarGroupMission", names)
        self.assertIn("projectSidebarGroupRecords", names)

    def test_feature_navigation_signal(self):
        selected = []
        self.sidebar.featureRequested.connect(selected.append)

        button = self.sidebar.findChild(
            QPushButton, "projectSidebarFeature1"
        )
        button.click()

        self.assertEqual(
            selected,
            ["着地・Drive・CAM・Main ロジック検証"],
        )

    def test_home_and_all_signals(self):
        selected = []
        self.sidebar.homeRequested.connect(
            lambda: selected.append("home")
        )
        self.sidebar.allRequested.connect(
            lambda: selected.append("all")
        )

        self.sidebar.home_button.click()
        self.sidebar.all_button.click()

        self.assertEqual(selected, ["home", "all"])

    def test_group_state_survives_refresh(self):
        button = self.sidebar.findChild(
            QPushButton, "projectSidebarGroupSensor"
        )
        self.assertFalse(button.isChecked())
        button.click()
        self.assertTrue(button.isChecked())

        self.sidebar.set_features(self.features)

        button = self.sidebar.findChild(
            QPushButton, "projectSidebarGroupSensor"
        )
        self.assertTrue(button.isChecked())

    def test_project_specific_entries(self):
        self.sidebar.set_features(
            ((0, "センサー実験・ログ解析"),)
        )

        self.assertIsNone(
            self.sidebar.findChild(
                QPushButton, "projectSidebarFeature1"
            )
        )

        self.assertIsNotNone(
            self.sidebar.findChild(
                QPushButton, "projectSidebarFeature0"
            )
        )


if __name__ == "__main__":
    unittest.main()
