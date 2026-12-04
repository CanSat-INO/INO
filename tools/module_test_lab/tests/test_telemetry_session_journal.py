import csv
import math

import pytest

from telemetry_session_journal import (
    TelemetrySessionJournal,
)


def sample(t=0.0):
    return {
        "time_s": t,
        "altitude_m": 30.0,
        "accel_mps2": 9.81,
        "pressure_pa": None,
        "phase": "descent",
        "source": "fixture",
    }


def test_write_and_reopen(tmp_path):
    journal = TelemetrySessionJournal(tmp_path)
    path = journal.path

    journal.append(sample())
    journal.append(sample(0.2))

    assert journal.count() == 2
    journal.close()

    recovered = TelemetrySessionJournal.open_existing(path)

    try:
        assert recovered.count() == 2
        assert recovered.recent()[-1]["time_s"] == 0.2
    finally:
        recovered.close()


def test_bounded_preview_retains_full_history(tmp_path):
    journal = TelemetrySessionJournal(tmp_path)

    try:
        for i in range(500):
            journal.append(sample(i * 0.2))

        assert journal.count() == 500
        assert len(journal.recent()) == 240
        assert len(journal.recent(10)) == 10
        assert journal.recent(1)[0]["time_s"] == pytest.approx(
            499 * 0.2
        )
    finally:
        journal.close()


def test_export_all_rows(tmp_path):
    journal = TelemetrySessionJournal(tmp_path)
    output = tmp_path / "export.csv"

    try:
        for i in range(300):
            journal.append(sample(i))

        journal.export_csv(output)

        with output.open(
            encoding="utf-8", newline=""
        ) as handle:
            rows = list(csv.DictReader(handle))

        assert len(rows) == 300
        assert rows[0]["time_s"] == "0.0"
        assert rows[-1]["time_s"] == "299.0"
    finally:
        journal.close()


def test_export_never_overwrites(tmp_path):
    journal = TelemetrySessionJournal(tmp_path)
    path = tmp_path / "existing.csv"
    path.write_text("original", encoding="utf-8")

    try:
        journal.append(sample())

        with pytest.raises(FileExistsError):
            journal.export_csv(path)

        assert path.read_text(
            encoding="utf-8"
        ) == "original"
    finally:
        journal.close()


def test_invalid_sample_not_recorded(tmp_path):
    journal = TelemetrySessionJournal(tmp_path)

    try:
        for bad_time in (-1, float("nan"), True):
            bad = sample()
            bad["time_s"] = bad_time

            with pytest.raises(ValueError):
                journal.append(bad)

        bad = sample()
        bad["accel_mps2"] = math.inf

        with pytest.raises(ValueError):
            journal.append(bad)

        assert journal.count() == 0
    finally:
        journal.close()


def test_sessions_have_unique_files(tmp_path):
    a = TelemetrySessionJournal(tmp_path)
    b = TelemetrySessionJournal(tmp_path)

    try:
        assert a.path != b.path

        a.append(sample())
        assert a.count() == 1
        assert b.count() == 0
    finally:
        a.close()
        b.close()
