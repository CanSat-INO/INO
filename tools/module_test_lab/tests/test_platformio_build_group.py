"""Verify that a recorded build group survives leader exit."""

import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication

from platformio_build_group import (
    BuildGroupIdentity,
    capture_build_group,
    group_members,
    signal_build_group,
)


RUNNER = (
    Path(__file__).resolve().parents[1]
    / "platformio_build_session.py"
)


def read_line(process):
    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:
        if process.canReadLine():
            return bytes(
                process.readLine()
            ).decode(errors="replace").split()

        process.waitForReadyRead(100)

    raise AssertionError("Worker response timeout")


def test_group_can_be_stopped_after_leader_exits():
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

print(
    "PARENT_READY",
    os.getpid(),
    os.getpgrp(),
    os.getsid(0),
    flush=True,
)

if sys.stdin.readline().strip() != "GO":
    sys.exit(3)

child_code = (
    "import signal,time;"
    "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
    "print('CHILD_READY',flush=True);"
    "time.sleep(12)"
)

child = subprocess.Popen(
    [sys.executable, "-B", "-u", "-c", child_code],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    text=True,
)

assert child.stdout.readline().strip() == "CHILD_READY"

print(
    "CHILD",
    child.pid,
    os.getpgid(child.pid),
    os.getsid(child.pid),
    flush=True,
)

time.sleep(12)
"""

    identity = None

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
        assert line[0] == "PARENT_READY"

        pid = int(line[1])
        pgid = int(line[2])
        sid = int(line[3])

        assert pid == int(process.processId())
        assert pid == pgid == sid
        assert pid != os.getpgrp()

        identity = capture_build_group(pid)

        assert identity is not None
        assert identity.pgid == pid

        print("グループ識別情報の保存: PASS", flush=True)

        process.write(b"GO\n")
        assert process.waitForBytesWritten(3000)

        line = read_line(process)

        assert len(line) == 4
        assert line[0] == "CHILD"

        child_pid = int(line[1])
        child_pgid = int(line[2])
        child_sid = int(line[3])

        assert child_pid != pid
        assert child_pgid == pid
        assert child_sid == pid
        assert child_pid in group_members(identity)

        print("子プロセス登録確認: PASS", flush=True)

        # 起動時刻が異なる識別情報からは
        # 絶対に停止信号を送らない。
        incorrect = replace(
            identity,
            leader_start_ticks=(
                identity.leader_start_ticks + 1
            ),
        )

        with patch(
            "platformio_build_group.os.killpg",
            side_effect=AssertionError(
                "Unverified group must not be signalled"
            ),
        ):
            assert signal_build_group(incorrect) == "unsafe"

        print("誤った識別情報の拒否: PASS", flush=True)

        # 最初の停止要求では、
        # 親だけが終了し、子は終了要求を無視する。
        assert signal_build_group(identity) == "group"
        assert process.waitForFinished(5000)

        assert child_pid in group_members(identity)

        print("親終了後の子プロセス検出: PASS", flush=True)

        # 保存した識別情報から残った子を停止
        assert signal_build_group(
            identity,
            force=True,
        ) == "group"

        for _ in range(60):
            members = group_members(identity)

            if members == ():
                break

            time.sleep(0.05)

        assert group_members(identity) == ()

        print("親終了後の子プロセス停止: PASS", flush=True)

    finally:
        # 例外発生時にも、事前に検証した
        # 専用グループだけを後始末する。
        if identity is not None:
            signal_build_group(identity, force=True)

        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(3000)


def test_shared_group_is_rejected():
    identity = BuildGroupIdentity(
        pgid=os.getpgrp(),
        leader_start_ticks=0,
    )

    with patch(
        "platformio_build_group.os.killpg",
        side_effect=AssertionError(
            "Shared group must not be signalled"
        ),
    ):
        assert signal_build_group(identity) == "unsafe"

    print("共有プロセスグループ拒否: PASS", flush=True)
