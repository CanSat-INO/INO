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

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from project_extension_manager_gui import ExtensionManagerDialog


def sample_entry(identifier, name, enabled=False):
    spec = SimpleNamespace(
        id=identifier,
        name=name,
        kind="tool",
        description=f"{name}の説明",
        requires=(),
    )
    return SimpleNamespace(spec=spec, enabled=enabled)


def remote_manifest(project_id="project-ino"):
    return SimpleNamespace(
        project_id=project_id,
        repository="example/ino",
        branch="development",
        found=True,
        sha256="a" * 64,
        extensions=(
            sample_entry("ros2", "ROS 2").spec,
        ),
    )


class ExtensionManagerTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.registry_patch = patch(
            "project_extension_manager_gui.list_entries",
            return_value=(),
        )
        self.registry = self.registry_patch.start()
        self.dialogs = []

    def make_dialog(self, project_id="project-ino"):
        dialog = ExtensionManagerDialog(project_id)
        self.dialogs.append(dialog)
        return dialog

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.close()
            dialog.deleteLater()

        self.app.processEvents()
        QCoreApplication.sendPostedEvents(
            None, QEvent.DeferredDelete
        )
        self.app.processEvents()

        self.registry_patch.stop()

    def test_opening_does_not_access_github(self):
        with (
            patch(
                "project_extension_manager_gui.fetch_project_manifest"
            ) as fetch,
            patch(
                "project_extension_manager_gui.approve_manifest"
            ) as approve,
            patch(
                "project_extension_manager_gui.set_enabled"
            ) as save,
        ):
            self.make_dialog()
            fetch.assert_not_called()
            approve.assert_not_called()
            save.assert_not_called()

    def test_existing_enabled_states_are_loaded(self):
        self.registry.return_value = (
            sample_entry("ros2", "ROS 2", True),
            sample_entry("gazebo", "Gazebo", False),
        )

        dialog = self.make_dialog()

        self.assertTrue(
            dialog._checks["ros2"].isChecked()
        )
        self.assertFalse(
            dialog._checks["gazebo"].isChecked()
        )

    def test_empty_registry_uses_dark_background(self):
        dialog = self.make_dialog()
        body = dialog.local_scroll.widget()

        self.assertEqual(
            body.objectName(),
            "extensionManagerLocalBody",
        )
        self.assertIn("#17283D", body.styleSheet())
        self.assertIn(
            "#17283D",
            dialog.local_scroll.viewport().styleSheet(),
        )

    def test_checkboxes_do_not_save_automatically(self):
        self.registry.return_value = (
            sample_entry("ros2", "ROS 2"),
        )

        with patch(
            "project_extension_manager_gui.set_enabled"
        ) as save:
            dialog = self.make_dialog()
            dialog._checks["ros2"].setChecked(True)
            save.assert_not_called()

            dialog.save_enabled()

            save.assert_called_once_with(
                "project-ino", ["ros2"]
            )

    def test_review_does_not_approve(self):
        reviewed = remote_manifest()

        with (
            patch(
                "project_extension_manager_gui.fetch_project_manifest",
                return_value=reviewed,
            ) as fetch,
            patch(
                "project_extension_manager_gui.approve_manifest"
            ) as approve,
        ):
            dialog = self.make_dialog()
            dialog.review_remote()

            fetch.assert_called_once_with("project-ino")
            approve.assert_not_called()
            self.assertTrue(
                dialog.approve_button.isEnabled()
            )
            self.assertIn(
                "example/ino",
                dialog.review_area.toPlainText(),
            )

    def test_approval_requires_explicit_confirmation(self):
        reviewed = remote_manifest()

        with (
            patch(
                "project_extension_manager_gui.fetch_project_manifest",
                return_value=reviewed,
            ),
            patch(
                "project_extension_manager_gui.approve_manifest"
            ) as approve,
        ):
            dialog = self.make_dialog()
            dialog.review_remote()

            with patch.object(
                dialog, "_confirm_approval",
                return_value=False,
            ):
                dialog.approve_reviewed()

            approve.assert_not_called()

            with patch.object(
                dialog, "_confirm_approval",
                return_value=True,
            ):
                dialog.approve_reviewed()

            approve.assert_called_once_with(
                "project-ino", reviewed
            )

    def test_invalid_local_registry_disables_save(self):
        self.registry.side_effect = ValueError(
            "不正な拡張設定"
        )

        dialog = self.make_dialog()

        self.assertFalse(
            dialog.save_button.isEnabled()
        )
        self.assertIn(
            "読み込めません",
            dialog.message.text(),
        )

    def test_project_ids_remain_separate(self):
        def entries_for(project_id):
            if project_id == "project-ino":
                return (
                    sample_entry("ros2", "ROS 2"),
                )
            if project_id == "project-regulus":
                return (
                    sample_entry(
                        "openrocket", "OpenRocket"
                    ),
                )
            return ()

        self.registry.side_effect = entries_for

        ino = self.make_dialog("project-ino")
        regulus = self.make_dialog("project-regulus")

        self.assertIn("ros2", ino._checks)
        self.assertNotIn("openrocket", ino._checks)

        self.assertIn("openrocket", regulus._checks)
        self.assertNotIn("ros2", regulus._checks)


if __name__ == "__main__":
    unittest.main()
