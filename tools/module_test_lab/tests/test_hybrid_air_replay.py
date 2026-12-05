import json
import os
import select
import signal
import subprocess
import time
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import pytest

REPLAY_DIR = Path(__file__).resolve().parents[2] / "hybrid_trials"
sys.path.insert(0, str(REPLAY_DIR))
from replay_air import flight_frames


def test_replay_uses_only_recorded_air_samples(tmp_path):
    trace = tmp_path / "mission-truth.jsonl"
    samples = [
        dict(handoff=phase, mission_elapsed_s=t, position_enu_m=[0, 0, t], yaw_deg=0)
        for t, phase in enumerate(("waiting", "waiting", "ground"))
    ]
    trace.write_text("".join(json.dumps(row) + "\n" for row in samples))
    assert [frame[0] for frame in flight_frames(trace)] == [0, 1]
    trace.write_text(json.dumps(samples[0]) + "\n")
    with pytest.raises(ValueError):
        flight_frames(trace)


def test_replay_world_is_visual_only():
    world = ET.parse(REPLAY_DIR / "replay_air.sdf").getroot().find("world")
    assert world.get("name") == "numerical_flight_replay"
    assert not world.findall(".//collision")
    assert not world.findall(".//sensor")
    assert all(model.findtext("static") == "true" for model in world.findall("model"))


@pytest.mark.skipif(sys.platform != "linux", reason="POSIX replay process groups run on Linux")
def test_repeated_stop_signals_allow_slow_process_group_cleanup(tmp_path):
    child_script = tmp_path / "slow_child.py"
    child_script.write_text(
        'import signal, subprocess, sys, time\n'
        'stopping = False\n'
        'def stop(*_):\n'
        '    global stopping\n'
        '    stopping = True\n'
        'signal.signal(signal.SIGINT, stop)\n'
        'leaf = len(sys.argv) > 1\n'
        'if not leaf:\n'
        '    descendant = subprocess.Popen([sys.executable, __file__, "leaf"], stdout=subprocess.PIPE)\n'
        '    assert descendant.stdout.readline() == b"ready\\n"\n'
        'print("ready", flush=True)\n'
        'while not stopping:\n'
        '    time.sleep(.02)\n'
        'time.sleep(1.4)\n'
        'if not leaf:\n'
        '    descendant.wait()\n',
        encoding="utf-8",
    )
    wrapper = r'''
import subprocess, sys, time
sys.path.insert(0, sys.argv.pop(1))
import replay_air

def replay(path, stop_requested):
    child = subprocess.Popen([sys.executable, str(path)], start_new_session=True, stdout=subprocess.PIPE)
    try:
        assert child.stdout.readline() == b"ready\n"
        print(child.pid, flush=True)
        while not stop_requested():
            time.sleep(.02)
        print("cleanup", flush=True)
    finally:
        replay_air.stop_gazebo(child)

replay_air.replay = replay
replay_air.main()
'''
    runner = subprocess.Popen(
        [sys.executable, "-c", wrapper, str(REPLAY_DIR), str(child_script)],
        stdout=subprocess.PIPE, text=True,
    )
    group = None

    def read_ready():
        assert select.select([runner.stdout], [], [], 10)[0], "runner readiness timed out"
        return runner.stdout.readline().strip()

    try:
        group = int(read_ready())
        runner.send_signal(signal.SIGTERM)
        assert read_ready() == "cleanup"
        for sig in (signal.SIGTERM, signal.SIGINT):
            time.sleep(.5)
            runner.send_signal(sig)
        assert runner.wait(timeout=10) == 0
        with pytest.raises(ProcessLookupError):
            os.killpg(group, 0)
    finally:
        if runner.poll() is None:
            runner.kill()
            runner.wait()
        if group is not None:
            try:
                os.killpg(group, signal.SIGKILL)
            except ProcessLookupError:
                pass
