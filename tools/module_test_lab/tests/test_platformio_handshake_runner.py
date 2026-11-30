"""Tests for the opt-in build-start handshake."""

import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication

from platformio_build_group import (
    capture_build_group,
    group_members,
    signal_build_group,
)


RUNNER = (
    Path(__file__).resolve().parents[1]
    / "platformio_build_session.py"
)


def start_worker(worker):
    app = QApplication.instance() or QApplication([])

    process = QProcess()
    process.setProcessChannelMode(
        QProcess.ProcessChannelMode.MergedChannels
    )

    process.start(
        sys.executable,
        [
            "-B",
            str(RUNNER),
            "--wait-go",
            sys.executable,
            "-B",
            "-u",
            "-c",
            worker,
        ],
    )

    assert process.waitForStarted(5000)
    return process


def read_ready(process):
    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:
        if process.canReadLine():
            line = bytes(
                process.readLine()
            ).decode(errors="replace").split()

            assert len(line) == 4, line
            assert line[0] == "PLATFORMIO_SESSION_READY"

            pid = int(line[1])
            pgid = int(line[2])
            sid = int(line[3])

            assert pid == int(process.processId())
            assert pid == pgid == sid
            assert pid > 1
            assert pid != os.getpgrp()

            identity = capture_build_group(pid)

            assert identity is not None
            assert identity.pgid == pid
            assert pid in group_members(identity)

            return identity

        process.waitForReadyRead(100)

    raise AssertionError("Handshake timeout")


def cleanup(process, identity):
    if identity is not None:
        signal_build_group(identity, force=True)

    if process.state() != QProcess.ProcessState.NotRunning:
        process.kill()
        process.waitForFinished(3000)


def test_build_waits_for_gui_permission():
    process = start_worker(
        "print('BUILD_STARTED', flush=True)"
    )

    identity = None

    try:
        identity = read_ready(process)

        print("独立セッションの識別: PASS", flush=True)

        assert not process.waitForReadyRead(150)

        assert (
            process.state()
            == QProcess.ProcessState.Running
        )

        print("開始許可前の待機: PASS", flush=True)

        process.write(b"GO\n")
        assert process.waitForBytesWritten(3000)
        assert process.waitForFinished(5000)

        output = bytes(
            process.readAllStandardOutput()
        ).decode(errors="replace")

        assert process.exitCode() == 0
        assert "BUILD_STARTED" in output

        print("開始許可後の実行: PASS", flush=True)

    finally:
        cleanup(process, identity)


def test_cancel_before_permission():
    process = start_worker(
        "print('MUST_NOT_START', flush=True)"
    )

    identity = None

    try:
        identity = read_ready(process)

        assert signal_build_group(identity) == "group"
        assert process.waitForFinished(5000)

        output = bytes(
            process.readAllStandardOutput()
        ).decode(errors="replace")

        assert "MUST_NOT_START" not in output

        print("許可前キャンセル: PASS", flush=True)

    finally:
        cleanup(process, identity)


def test_invalid_permission_is_rejected():
    process = start_worker(
        "print('MUST_NOT_START', flush=True)"
    )

    identity = None

    try:
        identity = read_ready(process)

        process.write(b"NO\n")
        assert process.waitForBytesWritten(3000)
        assert process.waitForFinished(5000)

        output = bytes(
            process.readAllStandardOutput()
        ).decode(errors="replace")

        assert process.exitCode() == 7
        assert "MUST_NOT_START" not in output

        print("不正な開始許可の拒否: PASS", flush=True)

    finally:
        cleanup(process, identity)
