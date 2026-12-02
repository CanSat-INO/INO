import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

import project_store as store
import project_settings
from project_extension_manifest import FORMAT
from project_extension_registry import (
    available,
    list_entries,
    paths,
)
from project_extension_remote import (
    REMOTE_PATH,
    fetch_project_manifest,
)
from project_extension_approval import approve_manifest


class FakeAPI:
    replies = {}

    def __init__(self, repository, branch):
        self.repository = repository
        self.branch = branch

    def _get_file(self, path):
        return self.replies.get(
            (self.repository, self.branch, path)
        )


class ApprovalTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        base_patch = patch.object(
            store, "base_dir",
            return_value=Path(self.tmp.name)
        )
        base_patch.start()
        self.addCleanup(base_patch.stop)

        api_patch = patch(
            "project_extension_remote.ProjectAPI",
            FakeAPI
        )
        api_patch.start()
        self.addCleanup(api_patch.stop)

        FakeAPI.replies = {}

        self.ino = store.create_project("INO")
        self.regulus = store.create_project("REGULUS")

        project_settings.save(
            self.ino.id,
            "CanSat-INO/INO",
            "feature/test",
        )
        project_settings.save(
            self.regulus.id,
            "Example/REGULUS",
            "main",
        )

    def publish_fake(self, project, extension="gazebo"):
        settings = project_settings.read(project.id)

        key = (
            settings["repository"],
            settings["branch"],
            REMOTE_PATH,
        )

        FakeAPI.replies[key] = json.dumps({
            "format": FORMAT,
            "extensions": [
                {
                    "id": extension,
                    "name": extension.upper(),
                    "kind": "launcher",
                    "requires": [],
                }
            ],
        }).encode("utf-8")

        return key

    def test_approved_import(self):
        self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)

        self.assertEqual(
            approve_manifest(self.ino.id, review),
            "imported",
        )

        self.assertEqual(
            available(self.ino.id)[0].id,
            "gazebo",
        )

    def test_disabled_after_import(self):
        self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)
        approve_manifest(self.ino.id, review)

        self.assertFalse(
            list_entries(self.ino.id)[0].enabled
        )

    def test_regulus_not_affected(self):
        self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)
        approve_manifest(self.ino.id, review)

        self.assertEqual(
            available(self.regulus.id), ()
        )

    def test_cross_project_review_rejected(self):
        self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)

        with self.assertRaises(ValueError):
            approve_manifest(self.regulus.id, review)

        self.assertEqual(
            available(self.regulus.id), ()
        )

    def test_remote_change_rejected(self):
        key = self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)

        self.publish_fake(self.ino, "rviz2")

        with self.assertRaises(ValueError):
            approve_manifest(self.ino.id, review)

        self.assertFalse(paths(self.ino.id)[0].exists())

    def test_branch_change_rejected(self):
        self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)

        project_settings.save(
            self.ino.id,
            "CanSat-INO/INO",
            "another-branch",
        )

        with self.assertRaises(ValueError):
            approve_manifest(self.ino.id, review)

    def test_same_manifest_is_idempotent(self):
        self.publish_fake(self.ino)
        review = fetch_project_manifest(self.ino.id)

        self.assertEqual(
            approve_manifest(self.ino.id, review),
            "imported",
        )
        self.assertEqual(
            approve_manifest(self.ino.id, review),
            "unchanged",
        )

    def test_existing_manifest_not_overwritten(self):
        self.publish_fake(self.ino, "gazebo")
        first = fetch_project_manifest(self.ino.id)
        approve_manifest(self.ino.id, first)

        self.publish_fake(self.ino, "graph")
        second = fetch_project_manifest(self.ino.id)

        with self.assertRaises(ValueError):
            approve_manifest(self.ino.id, second)

        self.assertEqual(
            available(self.ino.id)[0].id,
            "gazebo",
        )

    def test_same_repository_other_project_rejected(self):
        project_settings.save(
            self.regulus.id, "CanSat-INO/INO", "feature/test"
        )
        self.publish_fake(self.ino)
        reviewed = fetch_project_manifest(self.ino.id)

        with self.assertRaises(ValueError):
            approve_manifest(self.regulus.id, reviewed)

        self.assertFalse(paths(self.regulus.id)[0].exists())

    def test_missing_manifest_rejected(self):
        review = fetch_project_manifest(self.ino.id)

        with self.assertRaises(ValueError):
            approve_manifest(self.ino.id, review)


if __name__ == "__main__":
    unittest.main()
