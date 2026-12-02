import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from PySide6.QtWidgets import QApplication, QPushButton

from project_sidebar import ProjectSidebar, SIDEBAR_PALETTE


class SidebarColorTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.sidebar = ProjectSidebar()

        self.sidebar.set_features((
            (0, "センサー実験・ログ解析"),
            (1, "PlatformIOコード検証"),
            (2, "フェーズ別ミッション・仮想試験"),
            (3, "実験記録・チーム共有"),
            (4, "環境診断"),
        ))

        self.sidebar.show()
        self.app.processEvents()

    def tearDown(self):
        self.sidebar.close()
        self.app.processEvents()

    def test_category_colors(self):
        for key, (accent, group_bg, _) in SIDEBAR_PALETTE.items():
            if key == "other":
                continue

            button = self.sidebar.findChild(
                QPushButton,
                "projectSidebarGroup" + key.capitalize()
            )

            self.assertIsNotNone(button)
            self.assertIn(accent, button.styleSheet())
            self.assertIn(group_bg, button.styleSheet())

    def test_feature_accent_lines(self):
        mapping = {
            0: "sensor",
            1: "code",
            2: "mission",
            3: "records",
            4: "system",
        }

        for index, key in mapping.items():
            button = self.sidebar.findChild(
                QPushButton,
                f"projectSidebarFeature{index}"
            )

            self.assertIsNotNone(button)

            accent = SIDEBAR_PALETTE[key][0]
            self.assertIn(
                f"border-left: 3px solid {accent}",
                button.styleSheet()
            )

    def test_colors_survive_refresh(self):
        self.sidebar.set_features((
            (0, "センサー実験・ログ解析"),
        ))

        button = self.sidebar.findChild(
            QPushButton, "projectSidebarFeature0"
        )

        self.assertIn(
            SIDEBAR_PALETTE["sensor"][0],
            button.styleSheet()
        )

    def test_unknown_category_has_neutral_color(self):
        self.sidebar.set_features((
            (5, "独自機能サンプル"),
        ))

        button = self.sidebar.findChild(
            QPushButton, "projectSidebarGroupOther"
        )

        self.assertIsNotNone(button)
        self.assertIn(
            SIDEBAR_PALETTE["other"][0],
            button.styleSheet()
        )


if __name__ == "__main__":
    unittest.main()
