"""Run a validated build command in a separate Linux session.

This process replaces itself with the requested executable.
The GUI must validate the build plan before launching it.
"""

import os
import select
import sys
import time


def main():
    if sys.platform != "linux":
        raise SystemExit("Linux only")

    args = sys.argv[1:]

    wait_go = bool(
        args and args[0] == "--wait-go"
    )

    if wait_go:
        args = args[1:]

    if not args or not os.path.isabs(args[0]):
        raise SystemExit(
            "An absolute executable path is required"
        )

    program = args[0]

    if not os.path.isfile(program):
        raise SystemExit("Executable not found")

    if not os.access(program, os.X_OK):
        raise SystemExit("Executable is not runnable")

    # 新しいセッションとプロセスグループを作る。
    # forkせず、同じPIDで実行対象に置き換える。
    os.setsid()

    if wait_go:
        print(
            "PLATFORMIO_SESSION_READY",
            os.getpid(),
            os.getpgrp(),
            os.getsid(0),
            flush=True,
        )

        # GUIからのGOを最大10秒待機する。
        # 未許可・入力途絶・タイムアウト時は
        # ビルドを開始せず終了する。
        deadline = time.monotonic() + 10.0
        received = bytearray()

        while b"\n" not in received:
            remaining = deadline - time.monotonic()

            if remaining <= 0 or len(received) >= 16:
                raise SystemExit(7)

            readable, _, _ = select.select(
                [sys.stdin.fileno()],
                [],
                [],
                remaining,
            )

            if not readable:
                raise SystemExit(7)

            chunk = os.read(
                sys.stdin.fileno(),
                16 - len(received),
            )

            if not chunk:
                raise SystemExit(7)

            received.extend(chunk)

        if bytes(received) != b"GO\n":
            raise SystemExit(7)

    os.execv(program, args)


if __name__ == "__main__":
    main()
