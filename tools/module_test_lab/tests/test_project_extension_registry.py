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
from project_extension_manifest import FORMAT
from project_extension_registry import (
    available,
    list_entries,
    paths,
    read_enabled,
    set_enabled,
)


class RegistryTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        patcher = patch.object(
            store, "base_dir",
            return_value=Path(self.tmp.name),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.ino = store.create_project("INO")
        self.regulus = store.create_project("REGULUS")

    def add_manifest(self, project, ext_id="gazebo"):
        path, _ = paths(project.id)

        store.atomic_json(
            path,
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
            },
        )

    def test_both_start_empty(self):
        self.assertEqual(available(self.ino.id), ())
        self.assertEqual(available(self.regulus.id), ())

    def test_ino_extension_isolated(self):
        self.add_manifest(self.ino)

        self.assertEqual(
            available(self.ino.id)[0].id, "gazebo"
        )
        self.assertEqual(
            available(self.regulus.id), ()
        )

    def test_disabled_by_default(self):
        self.add_manifest(self.ino)

        self.assertFalse(
            list_entries(self.ino.id)[0].enabled
        )

    def test_enable_only_ino(self):
        self.add_manifest(self.ino)
        self.add_manifest(self.regulus, "graph")

        set_enabled(self.ino.id, ["gazebo"])

        self.assertTrue(
            list_entries(self.ino.id)[0].enabled
        )
        self.assertFalse(
            list_entries(self.regulus.id)[0].enabled
        )

    def test_unknown_extension_rejected(self):
        self.add_manifest(self.ino)

        with self.assertRaises(ValueError):
            set_enabled(self.ino.id, ["unknown"])

    def test_duplicate_selection_rejected(self):
        self.add_manifest(self.ino)

        with self.assertRaises(ValueError):
            set_enabled(
                self.ino.id, ["gazebo", "gazebo"]
            )

    def test_other_project_settings_rejected(self):
        self.add_manifest(self.ino)
        self.add_manifest(self.regulus)

        set_enabled(self.ino.id, ["gazebo"])

        _, source = paths(self.ino.id)
        _, target = paths(self.regulus.id)

        store.atomic_json(
            target,
            json.loads(source.read_text(encoding="utf-8")),
        )

        with self.assertRaises(ValueError):
            read_enabled(self.regulus.id)

    def test_removed_extension_not_listed(self):
        self.add_manifest(self.ino)
        set_enabled(self.ino.id, ["gazebo"])

        manifest, _ = paths(self.ino.id)

        store.atomic_json(
            manifest,
            {
                "format": FORMAT,
                "extensions": [],
            },
        )

        self.assertEqual(list_entries(self.ino.id), ())

    def test_symlink_manifest_rejected(self):
        manifest, _ = paths(self.ino.id)
        manifest.parent.mkdir(parents=True)

        external = Path(self.tmp.name) / "outside.json"
        external.write_text(
            json.dumps({
                "format": FORMAT,
                "extensions": [],
            }),
            encoding="utf-8",
        )

        manifest.symlink_to(external)

        with self.assertRaises(ValueError):
            available(self.ino.id)


if __name__ == "__main__":
    unittest.main()
