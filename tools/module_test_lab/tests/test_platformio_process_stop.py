"""Safety tests for stopping isolated build process groups."""

import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication

from platformio_process_stop import request_stop


RUNNER = (
    Path(__file__).resolve().parents[1]
    / "platformio_build_session.py"
)


def running(pid):
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except (FileNotFoundError, ProcessLookupError):
        return False
    return stat.rsplit(") ", 1)[1][0] not in ("Z", "X")


def read_line(process):
    deadline = time.monotonic() + 5
    buffer = bytearray()

    while time.monotonic() < deadline:
        if process.bytesAvailable():
            buffer.extend(
                bytes(process.readAllStandardOutput())
            )
            if b"\n" in buffer:
                return buffer.split(b"\n", 1)[0].decode().split()
        else:
            process.waitForReadyRead(100)

    raise AssertionError("Worker response timeout")


def test_isolated_build_stops_parent_and_child():
    app = QApplication.instance() or QApplication([])
    process = QProcess()
    process.setProcessChannelMode(
        QProcess.ProcessChannelMode.MergedChannels
    )

    worker = """
import os
import subprocess
import sys
import time

child = subprocess.Popen(
    [
        sys.executable,
        "-B",
        "-c",
        "import time; time.sleep(12)",
    ],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

print(
    "READY",
    os.getpid(),
    os.getpgrp(),
    child.pid,
    flush=True,
)

time.sleep(12)
"""

    pid = None
    child_pid = None
    verified = False

    try:
        process.start(
            sys.executable,
            [
                "-B",
                str(RUNNER),
                sys.executable,
                "-B",
                "-u",
                "-c",
                worker,
            ],
        )

        assert process.waitForStarted(5000)

        line = read_line(process)
        assert len(line) == 4
        assert line[0] == "READY"

        pid = int(line[1])
        pgid = int(line[2])
        child_pid = int(line[3])

        assert pid == int(process.processId())
        assert pgid == pid
        assert os.getsid(pid) == pid
        assert os.getpgid(child_pid) == pid
        assert pid != os.getpgrp()

        verified = True

        print("専用グループ検証: PASS", flush=True)

        assert request_stop(process) == "group"
        assert process.waitForFinished(5000)

        for _ in range(30):
            if not running(pid) and not running(child_pid):
                break
            time.sleep(0.1)

        assert not running(pid)
        assert not running(child_pid)

        print("親・子プロセス停止: PASS", flush=True)

    finally:
        if verified and pid is not None:
            try:
                if (
                    os.getpgid(pid) == pid
                    and os.getsid(pid) == pid
                    and pid != os.getpgrp()
                ):
                    os.killpg(pid, 9)
            except ProcessLookupError:
                pass

        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(3000)


def test_shared_group_is_never_signalled():
    app = QApplication.instance() or QApplication([])
    process = QProcess()

    try:
        process.start(
            sys.executable,
            [
                "-B",
                "-c",
                "import time; time.sleep(10)",
            ],
        )

        assert process.waitForStarted(5000)

        pid = int(process.processId())

        assert os.getpgid(pid) == os.getpgrp()

        with patch(
            "platformio_process_stop.os.killpg",
            side_effect=AssertionError(
                "Shared group must not be signalled"
            ),
        ):
            assert request_stop(process) == "single"

        assert process.waitForFinished(5000)

        print("共有グループへの信号禁止: PASS", flush=True)

    finally:
        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(3000)


def test_already_stopped_process():
    process = QProcess()

    assert request_stop(process) == "not-running"
    print("終了済みプロセス: PASS", flush=True)
