import hashlib
import json
import zipfile

import pytest

import project_store
import records
from simulation_runs import filter_rows, mark_run


def test_results_filter_preserves_legacy_and_project_ownership(tmp_path, monkeypatch):
    first, second, legacy = (tmp_path / name for name in ("first", "second", "legacy"))
    for folder in (first, second, legacy):
        folder.mkdir()
    monkeypatch.setenv(project_store.PROJECT_ENV, "1" * 32)
    mark_run(first, "stereo")
    monkeypatch.setenv(project_store.PROJECT_ENV, "2" * 32)
    mark_run(second, "sil")
    rows = [{"folder": str(folder)} for folder in (first, second, legacy)]
    assert [row["folder"] for row in filter_rows(rows, False)] == [str(second)]
    assert [row["project_id"] for row in filter_rows(rows, True)] == ["1" * 32, "2" * 32, None]
    monkeypatch.delenv(project_store.PROJECT_ENV)
    assert [row["folder"] for row in filter_rows(rows, False)] == [str(legacy)]


@pytest.mark.parametrize("failure", ["aggregate", "duplicate", "corrupt", "existing", "interrupted", "after_commit"])
def test_failed_bundle_preserves_ledger_and_attachments(tmp_path, monkeypatch, failure):
    monkeypatch.delenv(project_store.PROJECT_ENV, raising=False)
    monkeypatch.setattr(records, "DATA_DIR", tmp_path)
    monkeypatch.setattr(records, "RECORDS_FILE", tmp_path / "records.json")
    monkeypatch.setattr(records, "ATTACHMENTS_DIR", tmp_path / "attachments")
    old = records.add_record(records.new_record(scenario="existing"))
    rid = "f" * 32
    raw = b"sensor data"
    attachment = {"name": "data.csv", "sha256": hashlib.sha256(raw).hexdigest()}
    entries = [attachment, {**attachment, "name": "DATA.csv"}] if failure == "duplicate" else [attachment]
    new = {"id": rid, "attachments": entries}
    path = tmp_path / "import.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("records.json", json.dumps({
            "format": records.FORMAT, "version": records.FORMAT_VERSION, "records": [new],
        }))
        for item in entries:
            archive.writestr(f"attachments/{rid}/{item['name']}",
                             b"wrong" if failure == "corrupt" else raw)
    preserved = records.ATTACHMENTS_DIR / old["id"] / "keep.txt"
    preserved.parent.mkdir(exist_ok=True)
    preserved.write_bytes(b"preserve")
    before = records.RECORDS_FILE.read_bytes()
    if failure == "aggregate":
        monkeypatch.setattr(records, "MAX_BUNDLE_BYTES", 10)
    target = records.ATTACHMENTS_DIR / rid
    if failure == "existing":
        target.mkdir()
        (target / "data.csv").write_bytes(b"orphan")
    if failure in ("interrupted", "after_commit"):
        save = records.save_records

        def interrupt(entries):
            if failure == "after_commit":
                save(entries)
            raise KeyboardInterrupt

        monkeypatch.setattr(records, "save_records", interrupt)
    with pytest.raises(KeyboardInterrupt if failure in ("interrupted", "after_commit") else ValueError):
        records.import_bundle(path)
    assert preserved.read_bytes() == b"preserve"
    if failure == "after_commit":
        assert any(item["id"] == rid for item in records.load_records())
        assert (target / "data.csv").read_bytes() == raw
        return
    assert records.RECORDS_FILE.read_bytes() == before
    if failure == "existing":
        assert (target / "data.csv").read_bytes() == b"orphan"
    else:
        assert not target.exists()


@pytest.mark.parametrize("condition", ["roundtrip", "aggregate", "members", "manifest", "missing", "hash", "size", "duplicate"])
def test_export_and_import_use_same_limits(tmp_path, monkeypatch, condition):
    monkeypatch.delenv(project_store.PROJECT_ENV, raising=False)
    monkeypatch.setattr(records, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(records, "RECORDS_FILE", records.DATA_DIR / "records.json")
    monkeypatch.setattr(records, "ATTACHMENTS_DIR", records.DATA_DIR / "attachments")
    source = tmp_path / "input.csv"
    source.write_bytes(b"test")
    record = records.add_record(records.new_record(scenario="synthetic"), [source])
    attachment = records.ATTACHMENTS_DIR / record["id"] / source.name
    destination = tmp_path / "export.zip"
    if condition == "roundtrip":
        assert records.export_bundle([record["id"]], destination) == 1
        records.save_records([])
        attachment.unlink()
        assert records.import_bundle(destination)["added"] == 1
        assert records.load_records() == [record]
        assert attachment.read_bytes() == b"test"
        return
    destination.write_bytes(b"preserve existing destination")
    if condition == "aggregate":
        monkeypatch.setattr(records, "MAX_BUNDLE_BYTES", 32)
    elif condition == "members":
        monkeypatch.setattr(records, "MAX_BUNDLE_MEMBERS", 1)
    elif condition == "manifest":
        monkeypatch.setattr(records, "MAX_MANIFEST_BYTES", 20)
    elif condition == "missing":
        attachment.unlink()
    elif condition == "hash":
        attachment.write_bytes(b"else")
    elif condition == "size":
        attachment.write_bytes(b"extra bytes")
    elif condition == "duplicate":
        record["attachments"].append({**record["attachments"][0], "name": source.name.upper()})
        records.save_records([record])
    with pytest.raises(ValueError):
        records.export_bundle([record["id"]], destination)
    assert destination.read_bytes() == b"preserve existing destination"
