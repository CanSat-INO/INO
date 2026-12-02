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
from project_extension_manifest import FORMAT, MAX_BYTES
from project_extension_remote import (
    REMOTE_PATH,
    fetch_project_manifest,
)


class FakeAPI:
    replies = {}
    calls = []

    def __init__(self, repository, branch):
        self.repository = repository
        self.branch = branch

    def _get_file(self, path):
        key = (self.repository, self.branch, path)
        self.calls.append(key)

        response = self.replies.get(key)
        if isinstance(response, Exception):
            raise response

        return response


class RemoteTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        patcher = patch.object(
            store,
            "base_dir",
            return_value=Path(self.tmp.name),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        from project_extension_remote import ProjectAPI

        api_patcher = patch(
            "project_extension_remote.ProjectAPI",
            FakeAPI,
        )
        api_patcher.start()
        self.addCleanup(api_patcher.stop)

        FakeAPI.replies = {}
        FakeAPI.calls = []

        self.ino = store.create_project("INO")
        self.regulus = store.create_project("REGULUS")

        project_settings.save(
            self.ino.id,
            "CanSat-INO/INO",
            "feature/ino-test",
        )
        project_settings.save(
            self.regulus.id,
            "Example/REGULUS",
            "main",
        )

    def add_response(self, project, ext_id="gazebo"):
        settings = project_settings.read(project.id)
        key = (
            settings["repository"],
            settings["branch"],
            REMOTE_PATH,
        )

        FakeAPI.replies[key] = json.dumps(
            {
                "format": FORMAT,
                "extensions": [
                    {
                        "id": ext_id,
                        "name": ext_id.upper(),
                        "kind": "launcher",
                        "requires": [],
                    }
                ],
            }
        ).encode("utf-8")

        return key

    def test_ino_destination(self):
        key = self.add_response(self.ino)

        result = fetch_project_manifest(self.ino.id)

        self.assertEqual(
            result.repository, "CanSat-INO/INO"
        )
        self.assertEqual(
            result.branch, "feature/ino-test"
        )
        self.assertEqual(FakeAPI.calls, [key])
        self.assertTrue(result.found)

    def test_regulus_is_separate(self):
        self.add_response(self.ino, "gazebo")
        self.add_response(self.regulus, "graph")

        ino = fetch_project_manifest(self.ino.id)
        regulus = fetch_project_manifest(self.regulus.id)

        self.assertEqual(
            ino.extensions[0].id, "gazebo"
        )
        self.assertEqual(
            regulus.extensions[0].id, "graph"
        )

    def test_missing_manifest(self):
        result = fetch_project_manifest(self.regulus.id)

        self.assertFalse(result.found)
        self.assertEqual(result.extensions, ())

    def test_missing_repository_rejected(self):
        project_settings.save(
            self.regulus.id, "", "main"
        )

        with self.assertRaises(ValueError):
            fetch_project_manifest(self.regulus.id)

        self.assertEqual(FakeAPI.calls, [])

    def test_remote_command_rejected(self):
        key = self.add_response(self.ino)
        data = json.loads(
            FakeAPI.replies[key].decode("utf-8")
        )

        data["extensions"][0]["command"] = \
            "python unknown.py"

        FakeAPI.replies[key] = json.dumps(data).encode()

        with self.assertRaises(ValueError):
            fetch_project_manifest(self.ino.id)

    def test_oversized_manifest_rejected(self):
        key = self.add_response(self.ino)
        FakeAPI.replies[key] = b"x" * (MAX_BYTES + 1)

        with self.assertRaises(ValueError):
            fetch_project_manifest(self.ino.id)

    def test_duplicate_json_keys_rejected(self):
        key = self.add_response(self.ino)
        FakeAPI.replies[key] = (
            b'{"format":"cansat-lab-extensions-v1",'
            b'"format":"cansat-lab-extensions-v1",'
            b'"extensions":[]}'
        )

        with self.assertRaises(ValueError):
            fetch_project_manifest(self.ino.id)

    def test_invalid_json_rejected(self):
        key = self.add_response(self.ino)
        FakeAPI.replies[key] = b"{invalid"

        with self.assertRaises(ValueError):
            fetch_project_manifest(self.ino.id)

    def test_network_failure_propagates(self):
        key = self.add_response(self.ino)
        FakeAPI.replies[key] = RuntimeError(
            "simulated network failure"
        )

        with self.assertRaises(RuntimeError):
            fetch_project_manifest(self.ino.id)

    def test_fetch_does_not_enable_extension(self):
        self.add_response(self.ino)
        fetch_project_manifest(self.ino.id)

        folder = (
            self.ino.directory / ".extensions"
        )

        self.assertFalse(
            (folder / "settings.json").exists()
        )
        self.assertFalse(
            (folder / "manifest.json").exists()
        )


if __name__ == "__main__":
    unittest.main()
