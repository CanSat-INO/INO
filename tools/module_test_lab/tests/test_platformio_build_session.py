"""Test isolation of a QProcess-launched build tree."""

import os
import signal
import sys
import time
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication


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
    end = time.monotonic() + 5
    data = bytearray()

    while time.monotonic() < end:
        if process.bytesAvailable():
            data.extend(
                bytes(process.readAllStandardOutput())
            )
            if b"\n" in data:
                return data.split(b"\n", 1)[0].decode().split()
        else:
            process.waitForReadyRead(100)

    raise AssertionError("Worker response timeout")


def test_qprocess_starts_isolated_parent_and_child():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])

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
    "WORKER",
    os.getpid(),
    os.getpgrp(),
    os.getsid(0),
    flush=True,
)

if sys.stdin.readline().strip() != "GO":
    sys.exit(3)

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
    "CHILD",
    child.pid,
    os.getpgid(child.pid),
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
        assert line[0] == "WORKER"

        pid = int(line[1])
        pgid = int(line[2])
        sid = int(line[3])

        assert pid == int(process.processId())
        assert pid > 1
        assert pgid == pid
        assert sid == pid
        assert pgid != os.getpgrp()

        verified = True
        print("Qt独立起動: PASS", flush=True)

        process.write(b"GO\n")
        assert process.waitForBytesWritten(3000)

        line = read_line(process)
        assert len(line) == 3
        assert line[0] == "CHILD"

        child_pid = int(line[1])
        child_pgid = int(line[2])

        assert child_pid != pid
        assert child_pgid == pid

        assert running(pid)
        assert running(child_pid)

        print("子プロセスの分離: PASS", flush=True)

        # 現在動作中の、今回作成した
        # セッションリーダーだけを対象にする。
        assert os.getpgid(pid) == pid
        assert os.getsid(pid) == pid
        assert pid != os.getpgrp()

        os.killpg(pid, signal.SIGTERM)

        assert process.waitForFinished(5000)

        for _ in range(30):
            if not running(pid) and not running(child_pid):
                break
            time.sleep(0.1)

        assert not running(pid)
        assert not running(child_pid)

        print("Qt親・子プロセス停止: PASS", flush=True)

    finally:
        # 失敗時も、識別できた検証用グループに
        # 限って後始末する。
        if verified and pid is not None:
            try:
                if (
                    os.getpgid(pid) == pid
                    and os.getsid(pid) == pid
                    and pid != os.getpgrp()
                ):
                    os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(3000)


def test_runner_rejects_relative_executable():
    import subprocess

    result = subprocess.run(
        [
            sys.executable,
            "-B",
            str(RUNNER),
            "python",
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert result.returncode != 0
    assert "absolute executable path" in result.stderr
