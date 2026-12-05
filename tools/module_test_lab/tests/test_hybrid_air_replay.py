import json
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
