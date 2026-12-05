"""Local supervisor for three C++ module adapters and a virtual bench."""

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "ros2_ws/src/ino_mission_sim"
FIXTURE = ROOT / "examples/module_adapters/mechanism-fixture.json"


class StopRequested(Exception):
    pass


class WallTimeout(Exception):
    pass


def check_deadline(deadline):
    if time.monotonic() >= deadline:
        raise WallTimeout()


def interrupt(signum, frame):
    raise StopRequested()


def alive(proc):
    return proc.poll() is None


def owned_group_signal(proc, signum):
    if not alive(proc):
        return
    try:
        if proc.pid > 0 and os.getpgid(proc.pid) == proc.pid:
            os.killpg(proc.pid, signum)
    except ProcessLookupError:
        pass


def native_children(proc):
    """Snapshot direct child sessions owned by a resident adapter."""
    if not alive(proc):
        return []

    path = Path(f"/proc/{proc.pid}/task/{proc.pid}/children")
    try:
        return [int(pid) for pid in path.read_text().split()]
    except (OSError, ValueError):
        return []


def enable_child_subreaper():
    """Adopt orphaned descendants of this supervisor."""
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    PR_SET_CHILD_SUBREAPER = 36

    if libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0):
        error = ctypes.get_errno()
        raise OSError(error, "サブリーパー設定失敗")


def find_adopted_workers(binary, known):
    """Pin only adopted workers matching this SDK executable."""
    if binary is None:
        return []

    binary = Path(binary).resolve(strict=True)
    supervisor = os.getpid()
    children = Path(
        f"/proc/{supervisor}/task/{supervisor}/children"
    )

    known_pids = {pid for _, pid, _ in known}
    found = []

    try:
        pids = [int(p) for p in children.read_text().split()]
    except OSError:
        raise RuntimeError("子プロセス一覧を読み取れません")

    for pid in pids:
        if pid <= 1 or pid in known_pids:
            continue

        try:
            fd = os.pidfd_open(pid)
        except ProcessLookupError:
            continue

        matched = False
        try:
            exe = Path(os.readlink(f"/proc/{pid}/exe"))
            status = Path(f"/proc/{pid}/status").read_text()
            ppid = next(
                int(line.split()[1])
                for line in status.splitlines()
                if line.startswith("PPid:")
            )
            matched = (
                exe.resolve() == binary
                and ppid == supervisor
                and os.getpgid(pid) == pid
            )
        except (OSError, ValueError, StopIteration):
            pass

        if matched:
            found.append(("adopted", pid, fd))
        else:
            os.close(fd)

    return found


def stop_all(processes, sdk_binary=None):
    """Stop owned processes and track native workers without PID reuse."""
    import select

    worker_fds = []

    try:
        # Record worker identities before terminating the adapters.
        for name, proc in processes.items():
            if name not in ("main", "drive", "camera") or not alive(proc):
                continue

            for pid in native_children(proc):
                if pid <= 1:
                    continue

                try:
                    fd = os.pidfd_open(pid, 0)
                except ProcessLookupError:
                    continue

                keep = False
                try:
                    status = Path(f"/proc/{pid}/status").read_text()
                    parent = next(
                        int(line.split()[1])
                        for line in status.splitlines()
                        if line.startswith("PPid:")
                    )
                    keep = (
                        parent == proc.pid
                        and os.getpgid(pid) == pid
                    )
                except (OSError, ValueError, StopIteration):
                    pass

                if keep:
                    worker_fds.append((name, pid, fd))
                else:
                    os.close(fd)

        def worker_alive(fd):
            return not bool(select.select([fd], [], [], 0)[0])

        # First request cooperative shutdown.
        for proc in reversed(list(processes.values())):
            owned_group_signal(proc, signal.SIGINT)

        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if all(not alive(p) for p in processes.values()):
                break
            time.sleep(0.05)

        # Escalate only for launcher processes still running.
        for proc in processes.values():
            owned_group_signal(proc, signal.SIGTERM)

        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            if all(not alive(p) for p in processes.values()):
                break
            time.sleep(0.05)

        for proc in processes.values():
            owned_group_signal(proc, signal.SIGKILL)

        for proc in processes.values():
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass

        # Recover native workers adopted after an adapter crash.
        worker_fds.extend(
            find_adopted_workers(sdk_binary, worker_fds)
        )

        # A pidfd refers to the original native worker, even if
        # its numeric PID is subsequently reused.
        for name, pid, fd in worker_fds:
            if worker_alive(fd):
                try:
                    signal.pidfd_send_signal(fd, signal.SIGTERM)
                except ProcessLookupError:
                    pass

        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            if all(not worker_alive(fd)
                   for _, _, fd in worker_fds):
                break
            time.sleep(0.05)

        for name, pid, fd in worker_fds:
            if worker_alive(fd):
                try:
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            if all(not worker_alive(fd)
                   for _, _, fd in worker_fds):
                break
            time.sleep(0.05)

        remaining = [
            name for name, proc in processes.items()
            if alive(proc)
        ]
        remaining += [
            f"{name}-native:{pid}"
            for name, pid, fd in worker_fds
            if worker_alive(fd)
        ]

        if remaining:
            raise RuntimeError(
                "終了を確認できないプロセス: "
                + ", ".join(remaining)
            )

    finally:
        for _, _, fd in worker_fds:
            os.close(fd)


def start_process(name, command, runtime, env, processes):
    output = runtime / f"integrated-{name}.log"

    with output.open("x", encoding="utf-8") as log:
        proc = subprocess.Popen(
            command,
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    processes[name] = proc
    print(f"START {name} PID={proc.pid}", flush=True)
    return proc


def wait_for_bench(proc, logfile, wall_deadline):
    """Wait for the bench configuration event in its JSONL log."""
    import json

    bench_deadline = time.monotonic() + 30

    while time.monotonic() < bench_deadline:
        check_deadline(wall_deadline)
        if not alive(proc):
            raise RuntimeError(
                "仮想ベンチが起動中に終了しました"
            )

        try:
            with logfile.open(
                "r", encoding="utf-8"
            ) as stream:
                for line in stream:
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if (
                        isinstance(record, dict)
                        and record.get("kind") == "configuration"
                    ):
                        return

        except FileNotFoundError:
            pass

        time.sleep(0.2)

    check_deadline(wall_deadline)
    raise RuntimeError(
        "仮想ベンチのconfigurationを確認できません"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--sdk-build", required=True)
    parser.add_argument("--domain", type=int, required=True)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--wall-timeout-seconds", type=int, default=1800)

    args = parser.parse_args()

    runtime = Path(args.runtime).resolve(strict=True)
    config = Path(args.config).resolve(strict=True)
    sdk = Path(args.sdk_build).resolve(strict=True)

    if not runtime.is_dir():
        raise ValueError("実験記録フォルダがありません")

    if not config.is_file():
        raise ValueError("設定ファイルがありません")

    if not (sdk / "ino_module").is_file():
        raise ValueError("C++ SDKの実行ファイルがありません")

    if not os.access(sdk / "ino_module", os.X_OK):
        raise ValueError("C++ SDKに実行権限がありません")

    if not FIXTURE.is_file():
        raise ValueError("センサーフィクスチャがありません")

    if not 0 <= args.domain <= 232:
        raise ValueError("ROS_DOMAIN_IDが範囲外です")

    if not 1 <= args.wall_timeout_seconds <= 7200:
        raise ValueError("実時間の上限は1〜7200秒です")

    if args.validate_only:
        print("PASS: 起動条件の検証完了", flush=True)
        return 0

    names = ("bench", "main", "drive", "camera")
    if any((runtime / f"integrated-{n}.log").exists()
           for n in names):
        raise ValueError("既存の統合試験ログがあります")

    env = dict(os.environ)
    env["ROS_DOMAIN_ID"] = str(args.domain)
    env["INO_SDK_BUILD_DIR"] = str(sdk)
    env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONHOME", None)

    deadline = time.monotonic() + args.wall_timeout_seconds
    enable_child_subreaper()
    processes = {}

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)

    try:
        check_deadline(deadline)
        bench = start_process(
            "bench",
            [
                "bash",
                str(PACKAGE / "scripts/start-virtual.sh"),
                f"config:={config}",
                f"runtime:={runtime}",
                "gui:=false",
                "bench:=main",
                "bench_set:=drive=external,camera=external",
                "drive:=true",
                "bench_external_deploy:=true",
                f"bench_manual_sensors:={FIXTURE}",
                "bench_goal:=30.400020,130.900010,0",
                "camera_fps:=2",
            ],
            runtime, env, processes
        )

        wait_for_bench(
            bench, runtime / "module-events.jsonl", deadline
        )
        check_deadline(deadline)

        ros_setup = ROOT / "scripts/sim-environment.sh"
        module_script = ROOT / "scripts/run-module.sh"

        def start_role(role, mode):
            check_deadline(deadline)
            return start_process(
                role,
                [
                    "bash", "-c",
                    'set -e; source "$1"; ino_sim_wait; exec bash "$2" "$3" "$4"',
                    "--",
                    str(ros_setup),
                    str(module_script),
                    role,
                    mode,
                ],
                runtime, env, processes
            )

        start_role("drive", "example")
        start_role("camera", "example")

        # Allow ROS discovery before starting the short Main demo.
        check_deadline(deadline)
        time.sleep(min(2.0, max(0.0, deadline - time.monotonic())))
        check_deadline(deadline)

        start_role("main", "combined-example")

        check_deadline(deadline)
        print("READY: 3担当C++統合試験", flush=True)

        while True:
            check_deadline(deadline)
            for name, proc in processes.items():
                if not alive(proc):
                    raise RuntimeError(
                        f"{name} が予期せず終了しました: "
                        f"{proc.returncode}"
                    )
            time.sleep(0.2)

    except WallTimeout:
        print("TIMEOUT: 実時間の上限に到達", flush=True)
        return 124
    except StopRequested:
        print("STOP: 終了要求を受信", flush=True)
        return 0

    finally:
        print("CLEANUP: 全担当の終了処理", flush=True)
        stop_all(processes, sdk / "ino_module")
        print("CLEANUP: 終了処理完了", flush=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
