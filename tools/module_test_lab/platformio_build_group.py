"""Track and stop an isolated Linux build process group."""

import os
import signal
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BuildGroupIdentity:
    pgid: int
    leader_start_ticks: int


def _stat(pid):
    """Read process state, PGID, SID and start time."""
    try:
        raw = Path(f"/proc/{pid}/stat").read_text(
            encoding="utf-8"
        )
        fields = raw.rsplit(") ", 1)[1].split()

        return (
            fields[0],
            int(fields[2]),
            int(fields[3]),
            int(fields[19]),
        )
    except (OSError, IndexError, ValueError):
        return None


def capture_build_group(pid):
    """Record identity only for a dedicated session leader."""
    if sys.platform != "linux":
        return None

    pid = int(pid)

    if pid <= 1 or pid in (os.getpid(), os.getpgrp()):
        return None

    data = _stat(pid)

    if data is None:
        return None

    state, pgid, sid, start_ticks = data

    if state in ("Z", "X"):
        return None

    if pgid != pid or sid != pid:
        return None

    return BuildGroupIdentity(
        pgid=pid,
        leader_start_ticks=start_ticks,
    )


def group_members(identity):
    """Return active members, or None if identity is unsafe."""
    if sys.platform != "linux":
        return None

    if not isinstance(identity, BuildGroupIdentity):
        return None

    pgid = identity.pgid

    if (
        pgid <= 1
        or pgid == os.getpid()
        or pgid == os.getpgrp()
    ):
        return None

    # If the leader PID has been reused, reject the group.
    leader = _stat(pgid)

    if leader is not None:
        _, leader_pgid, leader_sid, start_ticks = leader

        if (
            start_ticks != identity.leader_start_ticks
            or leader_pgid != pgid
            or leader_sid != pgid
        ):
            return None

    members = []

    try:
        entries = list(Path("/proc").iterdir())
    except OSError:
        return None

    for entry in entries:
        if not entry.name.isdecimal():
            continue

        pid = int(entry.name)
        data = _stat(pid)

        if data is None:
            continue

        state, member_pgid, sid, start_ticks = data

        if member_pgid != pgid or sid != pgid:
            continue

        if start_ticks < identity.leader_start_ticks:
            return None

        if state not in ("Z", "X"):
            members.append(pid)

    return tuple(sorted(members))


def signal_build_group(identity, *, force=False):
    """Signal only the previously verified process group."""
    members = group_members(identity)

    if members is None:
        return "unsafe"

    if not members:
        return "empty"

    sig = signal.SIGKILL if force else signal.SIGTERM

    try:
        os.killpg(identity.pgid, sig)
    except ProcessLookupError:
        return "empty"
    except PermissionError:
        return "denied"

    return "group"
