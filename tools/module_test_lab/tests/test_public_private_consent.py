"""Public / Private automatic sharing consent tests."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import project_store as store
import project_settings as settings
import project_auto_core as core
import records
from test_project_auto import Server, FakeAPI


class PublicPrivateConsentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="cansat-consent-")
        self.addCleanup(temp.cleanup)

        self.root = Path(temp.name)
        self.data = self.root / "cansat_module_lab_data"

        self.project = store.create_project(
            "Public Private Test", "INO", root=self.data
        )

        base = patch.object(store, "base_dir", return_value=self.data)
        base.start()
        self.addCleanup(base.stop)

        self.server = Server()
        self.api = FakeAPI(self.server)
        self.doc = core.document(self.project)

        settings.save(self.project.id, "club/data", "main")

    def cycle(self, doc=None):
        return self.api.cycle(
            doc or self.doc, [], self.root / "attachments", set()
        )

    def approve(self):
        settings.grant_public_consent(
            self.project.id, "club/data", "main"
        )

    def test_public_without_consent_blocks_upload(self):
        self.server.private = False
        with self.assertRaises(core.SyncError):
            self.cycle()
        self.assertEqual(self.server.files, {})

    def test_public_with_consent_uploads_record(self):
        self.server.private = False
        self.approve()

        with (
            patch.dict(os.environ, {
                store.PROJECT_ENV: self.project.id
            }),
            patch.object(records, "DATA_DIR", self.project.directory),
            patch.object(
                records, "RECORDS_FILE",
                self.project.directory / "records.json"
            ),
            patch.object(
                records, "ATTACHMENTS_DIR",
                self.project.directory / "attachments"
            ),
        ):
            record = records.add_record(
                records.new_record(scenario="Public sync test")
            )
            result = self.api.cycle(
                self.doc,
                records.load_records(),
                records.ATTACHMENTS_DIR,
                set(),
            )

        self.assertEqual(result["sent"], 1)
        remote = (
            f"{core.REMOTE}/{self.project.id}/records/"
            f"{record['id']}.json"
        )
        self.assertIn(remote, self.server.files)

    def test_private_without_public_consent_works(self):
        self.server.private = True
        self.cycle()
        self.assertIn(
            f"{core.REMOTE}/{self.project.id}/project.json",
            self.server.files,
        )

    def test_wrong_destination_cannot_be_approved(self):
        with self.assertRaises(ValueError):
            settings.grant_public_consent(
                self.project.id, "club/other", "main"
            )
        self.assertFalse(
            settings.public_consent_matches(
                self.project.id, "club/data", "main"
            )
        )

    def test_branch_change_revokes_consent(self):
        self.approve()
        settings.save(self.project.id, "club/data", "other")
        self.assertFalse(
            settings.public_consent_matches(
                self.project.id, "club/data", "main"
            )
        )

    def test_consent_does_not_apply_to_other_project(self):
        other = store.create_project("Other Project", root=self.data)
        settings.save(other.id, "club/data", "main")
        self.approve()
        self.assertFalse(
            settings.public_consent_matches(
                other.id, "club/data", "main"
            )
        )

    def test_revocation_blocks_public_upload(self):
        self.server.private = False
        self.approve()
        settings.revoke_public_consent(self.project.id)

        with self.assertRaises(core.SyncError):
            self.cycle()

        self.assertEqual(self.server.files, {})


    def test_public_catalog_can_be_read_without_upload_consent(self):
        self.server.private = False
        result = self.api.catalog()
        self.assertIs(result["private"], False)
        self.assertEqual(result["projects"], [])
        self.assertTrue(all(
            method == "GET" for method, _ in self.server.calls
        ))

    def test_public_two_pc_records_attachments_and_conflicts(self):
        import project_share

        self.server.private = False
        project_id = self.project.id

        with (
            patch.dict(os.environ, {store.PROJECT_ENV: project_id}),
            patch.object(records, "DATA_DIR", self.project.directory),
            patch.object(
                records, "RECORDS_FILE",
                self.project.directory / "records.json"
            ),
            patch.object(
                records, "ATTACHMENTS_DIR",
                self.project.directory / "attachments"
            ),
        ):
            source = self.root / "measurement.csv"
            source.write_text("time,z\\n0,9.8\\n", encoding="utf-8")

            original = records.add_record(
                records.new_record(scenario="Two PC Public Test"),
                [source],
            )
            local = records.load_records()

            # Public: 同意なしでは送信禁止
            with self.assertRaises(core.SyncError):
                self.api.cycle(
                    self.doc, local,
                    records.ATTACHMENTS_DIR, set()
                )
            self.assertEqual(self.server.files, {})

            # 明示同意後に送信
            settings.grant_public_consent(
                project_id, "club/data", "main"
            )
            result = self.api.cycle(
                self.doc, local,
                records.ATTACHMENTS_DIR, set()
            )
            self.assertEqual(result["sent"], 1)

        remote_before = dict(self.server.files)

        # 別PCが同じプロジェクトに参加
        member_root = self.root / "member" / "cansat_module_lab_data"
        member = project_share.register(
            self.doc, member_root
        ).project

        with (
            patch.object(store, "base_dir", return_value=member_root),
            patch.dict(os.environ, {store.PROJECT_ENV: project_id}),
            patch.object(records, "DATA_DIR", member.directory),
            patch.object(
                records, "RECORDS_FILE",
                member.directory / "records.json"
            ),
            patch.object(
                records, "ATTACHMENTS_DIR",
                member.directory / "attachments"
            ),
        ):
            settings.save(project_id, "club/data", "main")

            # 参加だけではPublicへの送信は許可されない
            with self.assertRaises(core.SyncError):
                self.api.cycle(
                    self.doc, [],
                    records.ATTACHMENTS_DIR, set()
                )

            settings.grant_public_consent(
                project_id, "club/data", "main"
            )

            incoming = self.api.cycle(
                self.doc, [],
                records.ATTACHMENTS_DIR, set()
            )

            self.assertEqual(core.receive(incoming["received"])["added"], 1)
            self.assertEqual(records.load_records(), [original])

            attachment = original["attachments"][0]["name"]
            received_file = (
                records.ATTACHMENTS_DIR / original["id"] / attachment
            )
            self.assertEqual(
                received_file.read_bytes(),
                source.read_bytes()
            )

            # 同じ記録IDへの変更は上書きせず競合として検出
            changed = dict(original)
            changed["notes"] = "modified on second PC"
            records.save_records([changed])

            conflict = self.api.cycle(
                self.doc, records.load_records(),
                records.ATTACHMENTS_DIR, set()
            )

            self.assertIn(original["id"], conflict["conflicts"])
            self.assertEqual(records.load_records(), [changed])

        self.assertEqual(self.server.files, remote_before)


if __name__ == "__main__":
    unittest.main()
