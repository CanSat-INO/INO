"""Local, disk-backed telemetry journal.

No network access. No automatic deletion.
A session stores all records on disk and provides bounded previews.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import secrets
import sqlite3
from urllib.parse import quote


FIELDS = (
    "time_s",
    "altitude_m",
    "accel_mps2",
    "pressure_pa",
    "phase",
    "source",
)

MEASUREMENTS = (
    "altitude_m",
    "accel_mps2",
    "pressure_pa",
)


class TelemetrySessionJournal:
    def __init__(self, directory):
        folder = Path(directory).expanduser()

        if folder.is_symlink():
            raise ValueError("Journal directory is a symbolic link")

        folder.mkdir(parents=True, exist_ok=True, mode=0o700)

        if not folder.is_dir() or folder.is_symlink():
            raise ValueError("Invalid journal directory")

        stamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%dT%H%M%SZ")

        self.path = None

        for _ in range(5):
            candidate = folder / (
                f"telemetry-{stamp}-"
                f"{secrets.token_hex(8)}.sqlite3"
            )
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            try:
                fd = os.open(candidate, flags, 0o600)
                os.close(fd)
            except FileExistsError:
                continue

            self.path = candidate
            break

        if self.path is None:
            raise FileExistsError(
                "Could not create a unique journal"
            )

        self._db = sqlite3.connect(str(self.path))
        self._configure()
        self._db.execute("""
            CREATE TABLE telemetry (
                id INTEGER PRIMARY KEY,
                time_s REAL NOT NULL,
                altitude_m REAL,
                accel_mps2 REAL,
                pressure_pa REAL,
                phase TEXT NOT NULL,
                source TEXT NOT NULL
            )
        """)
        self._db.commit()

    def _configure(self):
        self._db.execute("PRAGMA synchronous=FULL")

    @classmethod
    def open_existing(cls, filename):
        """Open an existing journal without creating a replacement."""
        path = Path(filename).expanduser()

        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError(path)

        obj = cls.__new__(cls)
        obj.path = path

        uri = (
            "file:"
            + quote(str(path.absolute()), safe="/")
            + "?mode=rw"
        )

        obj._db = sqlite3.connect(uri, uri=True)
        obj._configure()

        obj._db.execute(
            "SELECT time_s, source FROM telemetry LIMIT 1"
        )
        return obj

    def append(self, sample):
        if not isinstance(sample, dict):
            raise TypeError("Telemetry sample must be a dictionary")

        try:
            t = sample["time_s"]
            values = [sample[k] for k in MEASUREMENTS]
            phase = sample["phase"]
            source = sample["source"]
        except KeyError as exc:
            raise ValueError(
                "Missing telemetry field"
            ) from exc

        if isinstance(t, bool):
            raise ValueError("Invalid time")

        try:
            t = float(t)
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError("Invalid time") from exc

        if not math.isfinite(t) or t < 0:
            raise ValueError("Invalid time")

        converted = []

        for value in values:
            if value is None:
                converted.append(None)
                continue

            if isinstance(value, bool):
                raise ValueError("Invalid measurement")

            try:
                value = float(value)
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(
                    "Invalid measurement"
                ) from exc

            if not math.isfinite(value):
                raise ValueError("Invalid measurement")

            converted.append(value)

        if not isinstance(phase, str) or not isinstance(
            source, str
        ):
            raise ValueError("Invalid metadata")

        if len(phase) > 1000 or len(source) > 1000:
            raise ValueError("Metadata too long")

        self._db.execute(
            """INSERT INTO telemetry (
                time_s, altitude_m, accel_mps2,
                pressure_pa, phase, source
            ) VALUES (?, ?, ?, ?, ?, ?)""",
            (t, *converted, phase, source),
        )

        # Commit each sample before acknowledging its storage.
        self._db.commit()

    def count(self):
        return self._db.execute(
            "SELECT COUNT(*) FROM telemetry"
        ).fetchone()[0]

    def recent(self, limit=240):
        """Return a bounded window, never the full experiment."""
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 1 <= limit <= 240
        ):
            raise ValueError("Invalid preview limit")

        columns = ", ".join(FIELDS)
        rows = self._db.execute(
            f"SELECT {columns} FROM telemetry "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()

        return [
            dict(zip(FIELDS, row))
            for row in reversed(rows)
        ]

    def export_csv(self, filename):
        """Stream all records to a new CSV without overwriting."""
        if not self.count():
            raise ValueError("No telemetry to export")

        columns = ", ".join(FIELDS)

        with open(
            filename, "x", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(FIELDS)

            for row in self._db.execute(
                f"SELECT {columns} "
                "FROM telemetry ORDER BY id"
            ):
                writer.writerow(row)

    def close(self):
        if self._db is not None:
            self._db.close()
            self._db = None
