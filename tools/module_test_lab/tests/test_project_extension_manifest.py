import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from project_extension_manifest import (
    FORMAT, load_manifest, parse_manifest
)


def sample():
    return {
        "format": FORMAT,
        "extensions": [
            {
                "id": "gazebo",
                "name": "Gazebo",
                "kind": "launcher",
                "description": "シミュレーション連携",
                "requires": ["gazebo", "ros2"],
            }
        ],
    }


class ManifestTests(unittest.TestCase):

    def test_valid(self):
        result = parse_manifest(sample())
        self.assertEqual(result[0].id, "gazebo")
        self.assertEqual(result[0].requires, ("gazebo", "ros2"))

    def test_empty_manifest(self):
        self.assertEqual(
            parse_manifest({"format": FORMAT, "extensions": []}),
            (),
        )

    def test_duplicate_ids_rejected(self):
        data = sample()
        data["extensions"].append(data["extensions"][0].copy())
        with self.assertRaises(ValueError):
            parse_manifest(data)

    def test_commands_rejected(self):
        data = sample()
        data["extensions"][0]["command"] = "echo unsafe"
        with self.assertRaises(ValueError):
            parse_manifest(data)

    def test_invalid_id_rejected(self):
        data = sample()
        data["extensions"][0]["id"] = "../gazebo"
        with self.assertRaises(ValueError):
            parse_manifest(data)

    def test_invalid_kind_rejected(self):
        data = sample()
        data["extensions"][0]["kind"] = "arbitrary-code"
        with self.assertRaises(ValueError):
            parse_manifest(data)

    def test_read_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            path.write_text(json.dumps(sample()), encoding="utf-8")
            self.assertEqual(load_manifest(path)[0].name, "Gazebo")

    def test_invalid_json_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            path.write_text("{invalid", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_manifest(path)


if __name__ == "__main__":
    unittest.main()
