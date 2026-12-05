"""Replay recorded numerical flight in a separate Gazebo world."""
import argparse
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
from uuid import uuid4


def flight_frames(path):
    frames = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.endswith("\n"):
                break
            row = json.loads(line)
            # Older mission records have the same numeric flight fields, without handoff.
            if row.get("handoff", "waiting") != "waiting" or "yaw_deg" not in row:
                break
            position = row["position_enu_m"]
            stamp = row["mission_elapsed_s"]
            yaw = row["yaw_deg"]
            if (len(position) != 3 or not all(math.isfinite(v) for v in (*position, stamp, yaw))
                    or frames and stamp <= frames[-1][0]):
                raise ValueError("Invalid numerical flight sample")
            frames.append((stamp, position, yaw))
    if len(frames) < 2:
        raise ValueError("No numerical flight trajectory to replay")
    return frames


def pose_message(frame, pose_type):
    _, (x, y, z), yaw = frame
    yaw = math.radians(yaw)
    pose = pose_type(name="numerical_replay_only")
    pose.position.x, pose.position.y, pose.position.z = x, y, z + .05
    pose.orientation.z, pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    return pose


def stop_gazebo(child):
    # Gazebo can leave a server or GUI in the group after its launcher exits.
    for sig, timeout in ((signal.SIGINT, 6), (signal.SIGTERM, 3), (signal.SIGKILL, 1)):
        try:
            os.killpg(child.pid, sig)
        except ProcessLookupError:
            child.wait()
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            child.poll()  # Reap the launcher even if a descendant is still running.
            try:
                os.killpg(child.pid, 0)
            except ProcessLookupError:
                child.wait()
                return
            time.sleep(.05)
    raise RuntimeError("Gazebo replay process group did not exit")


def replay(path, stop_requested):
    frames = flight_frames(path)
    # Set before constructing any Gazebo transport object or starting Gazebo.
    os.environ["GZ_PARTITION"] = "ino_air_replay_" + uuid4().hex
    from gz.transport import Node
    from gz.msgs.boolean_pb2 import Boolean
    from gz.msgs.pose_pb2 import Pose

    node = Node()
    service = "/world/numerical_flight_replay/set_pose"
    with tempfile.TemporaryDirectory(prefix="ino-air-replay-") as tmp:
        scene = Path(__file__).with_name("replay_air.sdf")
        local = Path(tmp) / scene.name
        local.write_bytes(scene.read_bytes())
        child = subprocess.Popen(["gz", "sim", "-r", str(local)], start_new_session=True)
        try:
            elapsed = time.monotonic() + 45
            initial = pose_message(frames[0], Pose)
            while not stop_requested() and child.poll() is None and time.monotonic() < elapsed:
                ok, response = node.request(service, initial, Pose, Boolean, 500)
                if ok and response.data:
                    break
            else:
                if stop_requested():
                    return
                raise RuntimeError("Gazebo replay world did not become ready")
            start = time.monotonic()
            print("Gazebo numerical flight replay started (visual only)", flush=True)
            for frame in frames:
                due = start + frame[0] - frames[0][0]
                while not stop_requested() and child.poll() is None:
                    delay = due - time.monotonic()
                    if delay <= 0:
                        break
                    time.sleep(min(delay, .1))
                if stop_requested() or child.poll() is not None:
                    return
                ok, response = node.request(service, pose_message(frame, Pose), Pose, Boolean, 500)
                if not ok or not response.data:
                    raise RuntimeError("Gazebo replay pose update failed")
            print(f"Gazebo numerical flight replay complete: {len(frames)} samples", flush=True)
            while not stop_requested() and child.poll() is None:
                time.sleep(.1)
        finally:
            stop_gazebo(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()

    stopping = False

    def request_stop(*_):
        nonlocal stopping
        stopping = True

    # Signals request a stop. In particular, they cannot unwind the finally
    # block that owns Gazebo's process group.
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    try:
        replay(args.trace, lambda: stopping)
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
