"""Supervise compiler and worker processes without mixing logs with CLI progress."""

import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time


class Cancelled(Exception):
    pass


class RunProcess:
    def __init__(self, cancel_file: Path | None = None):
        self.cancel_file = cancel_file
        self.reason = None

    def request_cancel(self, signum, _frame):
        self.reason = f"received {signal.Signals(signum).name}"

    def check(self):
        if self.reason is None and self.cancel_file is not None and self.cancel_file.exists():
            self.reason = "cancellation requested by caller"
        if self.reason is not None:
            raise Cancelled(self.reason)

    def run(self, command, *, timeout, **kwargs):
        self.check()
        deadline = time.monotonic() + timeout
        group = {"start_new_session": True} if os.name == "posix" else {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        child = subprocess.Popen(command, **group, **kwargs)
        try:
            while True:
                self.check()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    stdout, stderr = child.communicate(timeout=min(.15, remaining))
                except subprocess.TimeoutExpired:
                    continue
                # A cancellation concurrent with process exit still wins before publish.
                self.check()
                if child.returncode:
                    raise subprocess.CalledProcessError(child.returncode, command, stdout, stderr)
                return stdout
        except BaseException:
            self.stop(child)
            raise

    def run_with_input(self, command, *, input, **kwargs):
        # A seekable anonymous file preserves all input across cancellation polls.
        with tempfile.TemporaryFile() as stream:
            stream.write(input.encode("utf-8"))
            stream.seek(0)
            return self.run(command, stdin=stream, **kwargs)

    @staticmethod
    def stop(child):
        if os.name == "posix":
            # Address the session created for this invocation, including compiler
            # subprocesses. Never signal the CLI's own group or a global process name.
            for signum in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(child.pid, signum)
                except ProcessLookupError:
                    break
                if signum == signal.SIGTERM:
                    deadline = time.monotonic() + .75
                    while time.monotonic() < deadline:
                        child.poll()
                        try:
                            os.killpg(child.pid, 0)
                        except ProcessLookupError:
                            break
                        time.sleep(.025)
        elif child.poll() is None:
            try:
                subprocess.run(["taskkill", "/pid", str(child.pid), "/f", "/t"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if child.poll() is None:
            child.kill()
        child.wait()
