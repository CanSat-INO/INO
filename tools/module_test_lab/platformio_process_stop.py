"""Stop a dedicated Linux build process group safely."""

import os
import signal
import sys

from PySide6.QtCore import QProcess


def request_stop(process, *, force=False):
    """Signal an isolated build group, or stop only its parent."""

    if process.state() == QProcess.ProcessState.NotRunning:
        return "not-running"

    pid = int(process.processId())

    if (
        sys.platform == "linux"
        and pid > 1
        and pid != os.getpid()
        and pid != os.getpgrp()
    ):
        try:
            pgid = os.getpgid(pid)
            sid = os.getsid(pid)

            # Signal the group only when the QProcess child
            # is its own session and process-group leader.
            if pgid == pid and sid == pid:
                sig = (
                    signal.SIGKILL if force
                    else signal.SIGTERM
                )
                os.killpg(pid, sig)
                return "group"

        except (ProcessLookupError, PermissionError):
            pass

    # Never signal a shared process group.
    process.kill()
    return "single"
