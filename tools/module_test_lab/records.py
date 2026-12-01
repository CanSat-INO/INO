"""Local experiment ledger, safe ZIP sharing, and CSV export (stdlib only)."""
from __future__ import annotations
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid
import zipfile
import contextlib
import functools
import threading

import project_store

DATA_DIR = project_store.data_dir()
RECORDS_FILE = DATA_DIR / "records.json"
ATTACHMENTS_DIR = DATA_DIR / "attachments"
FORMAT = "cansat-module-lab-records"
FORMAT_VERSION = 1
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_BUNDLE_BYTES = 128 * 1024 * 1024
MAX_BUNDLE_MEMBERS = 20_001
MAX_ARCHIVE_BYTES = MAX_BUNDLE_BYTES + 8 * 1024 * 1024
MAX_MANIFEST_BYTES = 2_000_000
MAX_BUNDLE_RECORDS = 1000
MAX_RECORD_ATTACHMENTS = 20
_mutex = threading.RLock()
_transaction_state = threading.local()


@contextlib.contextmanager
def transaction():
    """Serialize complete ledger changes across UI, workers and processes."""
    with _mutex:
        if getattr(_transaction_state, 'depth', 0):
            yield
            return
        project_store._safe_chain(DATA_DIR)
        project_store._safe_chain(RECORDS_FILE)
        project_store._safe_chain(ATTACHMENTS_DIR)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        path = project_store._safe_chain(DATA_DIR / '.records.lock')
        with path.open('a+b') as stream:
            if os.name == 'posix':
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            else:
                import msvcrt
                if stream.tell() == 0:
                    stream.write(b'0');stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            _transaction_state.depth = 1
            try:
                yield
            finally:
                _transaction_state.depth = 0
                if os.name == 'posix':
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
                else:
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def locked(function):
    @functools.wraps(function)
    def wrapped(*args, **kwargs):
        with transaction():
            return function(*args, **kwargs)
    return wrapped


@locked
def setup_data():
    ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)
    if not RECORDS_FILE.exists():
        save_records([])


@locked
def load_records() -> list[dict]:
    setup_data()
    data = json.loads(RECORDS_FILE.read_text(encoding="utf-8"))
    if data.get("format") != FORMAT or data.get("version") != FORMAT_VERSION:
        raise ValueError("Unsupported local record format")
    return data["records"]


@locked
def save_records(records: list[dict]):
    records = [project_store.validate_record_project(record) for record in records]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"format": FORMAT, "version": FORMAT_VERSION, "records": records}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    fd, name = tempfile.mkstemp(dir=DATA_DIR, prefix=".records-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(name, RECORDS_FILE)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def new_record(**kwargs) -> dict:
    result = {
        "id": uuid.uuid4().hex,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "module": "着地検知",
        "tester": "",
        "mode": "仮想参考モデル",
        "scenario": "",
        "code_version": "",
        "status": "未判定",
        "expected": "",
        "observed": "",
        "notes": "",
        "metrics": {},
        "attachments": [],
    }
    result.update(kwargs)
    if project_store.active_id():
        result["project_id"] = project_store.active_id()
    return result


@locked
def add_record(record: dict, attachment_sources: list[Path] | None = None) -> dict:
    record = project_store.validate_record_project(record)
    existing = load_records()
    if any(r["id"] == record["id"] for r in existing):
        raise ValueError("Duplicate ID")
    for src in attachment_sources or []:
        src = Path(src)
        if not src.is_file() or src.stat().st_size > MAX_ATTACHMENT_BYTES:
            raise ValueError(f"Attachment not found or >10 MB: {src}")
        # Names are stored under a generated ID directory, never user-controlled paths.
        safe_name = src.name
        target = ATTACHMENTS_DIR / record["id"] / safe_name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        record["attachments"].append({
            "name": safe_name,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "bytes": target.stat().st_size,
        })
    existing.append(record)
    save_records(existing)
    return record


@locked
def store_trace(record: dict, trace: list[dict]):
    project_store.validate_record_project(record)
    ATTACHMENTS_DIR.joinpath(record["id"]).mkdir(parents=True, exist_ok=True)
    dest = ATTACHMENTS_DIR / record["id"] / "virtual_sensor_trace.csv"
    with dest.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["time_s", "imu_z_mps2", "pressure_pa", "truth_contact"])
        w.writeheader()
        w.writerows(trace)
    record["attachments"].append({"name": dest.name,
        "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(), "bytes": dest.stat().st_size})


def _check_bundle_limits(count, total):
    if count > MAX_BUNDLE_MEMBERS or total > MAX_BUNDLE_BYTES:
        raise ValueError("実験ZIPの展開後容量またはファイル数が上限を超えています。")


def _bundle_entries(entries):
    if not isinstance(entries, list) or len(entries) > MAX_BUNDLE_RECORDS:
        raise ValueError("Too many records")
    seen_ids = set()
    for entry in entries:
        record = project_store.validate_record_project(entry, allow_unclassified=True)
        rid = record.get("id")
        if not isinstance(rid, str) or not project_store.ID_RE.fullmatch(rid) or rid in seen_ids:
            raise ValueError("Invalid or duplicate record ID")
        seen_ids.add(rid)
        items = record.get("attachments", [])
        if not isinstance(items, list) or len(items) > MAX_RECORD_ATTACHMENTS:
            raise ValueError("Too many attachments")
        names = set()
        for item in items:
            name = item.get("name") if isinstance(item, dict) else None
            if (not isinstance(name, str) or name in ("", ".", "..") or
                    Path(name).name != name or "/" in name or chr(92) in name or
                    name.casefold() in names):
                raise ValueError("Invalid or duplicate attachment filename")
            names.add(name.casefold())
        yield record, items


def _check_attachment_size(item, size):
    expected = item.get("bytes", size)
    if (size > MAX_ATTACHMENT_BYTES or type(expected) is not int or expected != size):
        raise ValueError("Attachment too large or size mismatch")


def _copy_verified_attachment(incoming, output, item, expected_size):
    digest = hashlib.sha256()
    size = 0
    for chunk in iter(lambda: incoming.read(1024 * 1024), b""):
        size += len(chunk)
        if size > expected_size:
            raise ValueError("Attachment size changed")
        digest.update(chunk)
        output.write(chunk)
    if size != expected_size or digest.hexdigest() != item.get("sha256"):
        raise ValueError("Attachment checksum or size mismatch")


@locked
def export_bundle(record_ids: list[str], destination: Path) -> int:
    ids = set(record_ids)
    selected = [r for r in load_records() if r["id"] in ids]
    if not selected:
        raise ValueError("No records selected")
    entries = list(_bundle_entries(selected))
    payload = json.dumps({"format": FORMAT, "version": FORMAT_VERSION, "records": selected},
                         ensure_ascii=False, indent=2).encode("utf-8")
    if len(payload) > MAX_MANIFEST_BYTES:
        raise ValueError("実験ZIPの台帳が大きすぎます。")
    sources = []
    total = len(payload)
    for record, items in entries:
        for item in items:
            name = item["name"]
            rid = record["id"]
            source = project_store._safe_chain(ATTACHMENTS_DIR / rid / name)
            if not source.is_file():
                raise ValueError(f"Missing attachment: {name}")
            size = source.stat().st_size
            _check_attachment_size(item, size)
            sources.append((source, f"attachments/{rid}/{name}", item, size))
            total += size
    _check_bundle_limits(1 + len(sources), total)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".export-", dir=destination.parent) as scratch:
        staged_zip = Path(scratch) / "bundle.zip"
        with zipfile.ZipFile(staged_zip, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("records.json", payload)
            for source, member, item, size in sources:
                with source.open("rb") as incoming, archive.open(member, "w") as output:
                    _copy_verified_attachment(incoming, output, item, size)
        if staged_zip.stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError("実験ZIPのファイル容量が上限を超えています。")
        os.replace(staged_zip, destination)
    return len(selected)


@locked
def import_bundle(bundle_path: Path) -> dict:
    if bundle_path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("実験ZIPのファイル容量が上限を超えています。")
    existing = load_records()
    known = {r["id"]: r for r in existing}
    skipped = conflicts = 0
    staged = []
    with zipfile.ZipFile(bundle_path) as archive, tempfile.TemporaryDirectory(
            prefix=".bundle-", dir=ATTACHMENTS_DIR) as scratch:
        infos = archive.infolist()
        members = {info.filename: info for info in infos}
        _check_bundle_limits(len(infos), sum(info.file_size for info in infos))
        if len(infos) != len(members):
            raise ValueError("Duplicate ZIP member")
        if "records.json" not in members or members["records.json"].file_size > MAX_MANIFEST_BYTES:
            raise ValueError("Invalid experiment ZIP (records.json missing or too large)")
        obj = json.loads(archive.read("records.json"))
        if not isinstance(obj, dict) or obj.get("format") != FORMAT or obj.get("version") != FORMAT_VERSION:
            raise ValueError("Unsupported ZIP record format")
        for record, items in _bundle_entries(obj.get("records", [])):
            rid = record["id"]
            attachments = []
            for item in items:
                name = item["name"]
                info = members.get(f"attachments/{rid}/{name}")
                if info is None or info.is_dir():
                    raise ValueError(f"Missing attachment: {name}")
                _check_attachment_size(item, info.file_size)
                attachments.append((name, item, info))
            if rid in known:
                if known[rid] == record:
                    skipped += 1
                else:
                    conflicts += 1
                continue
            target = project_store._safe_chain(ATTACHMENTS_DIR / rid)
            if target.exists() and (not target.is_dir() or any(target.iterdir())):
                raise ValueError("既存の添付フォルダーを保護するため取り込みを中止しました。")
            stage = Path(scratch) / rid
            stage.mkdir()
            for name, item, info in attachments:
                with archive.open(info) as incoming, (stage / name).open("xb") as output:
                    _copy_verified_attachment(incoming, output, item, info.file_size)
            staged.append((record, stage, target))
        created_dirs = []
        created_files = []
        ledger_before = hashlib.sha256(RECORDS_FILE.read_bytes()).digest()
        try:
            for _, stage, target in staged:
                if not target.exists():
                    target.mkdir()
                    created_dirs.append(target)
                target = project_store._safe_chain(target)
                for source in stage.iterdir():
                    dest = target / source.name
                    with source.open("rb") as incoming, dest.open("xb") as output:
                        created_files.append(dest)
                        shutil.copyfileobj(incoming, output, 1024 * 1024)
            if staged:
                save_records(existing + [record for record, _, _ in staged])
        except BaseException:
            # An interrupt can arrive immediately after the atomic ledger replace.
            # Keep its attachments if the new ledger is already visible.
            if hashlib.sha256(RECORDS_FILE.read_bytes()).digest() == ledger_before:
                for dest in reversed(created_files):
                    dest.unlink()
                for target in reversed(created_dirs):
                    target.rmdir()
            raise
    return {"added": len(staged), "skipped": skipped, "conflicts": conflicts}


def export_csv(destination: Path) -> int:
    records = load_records()
    fields = ["id", "created_at", "module", "tester", "mode", "scenario", "code_version",
              "status", "expected", "observed", "notes", "delay_s", "detected_time_s", "attachment_names"]
    with Path(destination).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in records:
            row = {k: r.get(k, "") for k in fields}
            row["delay_s"] = r.get("metrics", {}).get("delay_s", "")
            row["detected_time_s"] = r.get("metrics", {}).get("detected_time_s", "")
            row["attachment_names"] = "; ".join(a.get("name", "") for a in r.get("attachments", []))
            writer.writerow(row)
    return len(records)
