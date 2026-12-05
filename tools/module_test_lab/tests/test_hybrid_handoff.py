import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hybrid_trials"))
from handoff import FinishConfirmation, Handoff, Pose, goal_reached


def on_ground():
    handoff = Handoff()
    pose = Pose(.6, .2, .012, 0.)
    handoff.begin(pose, 1)
    handoff.acknowledge(True, 2)
    handoff.observe(pose, 0., 0., 3)
    handoff.observe(pose, 0., 0., 250_000_003)
    return handoff


def test_handoff_requires_fresh_and_stationary_pose():
    transfer = Handoff(timeout_s=5)
    pose = Pose(.6, .2, .012, 0.)
    with pytest.raises(ValueError):
        transfer.deploy(0, 1.)
    transfer.begin(pose, 1)
    transfer.acknowledge(True, 2)
    transfer.observe(pose, 0., 0., 2)
    assert transfer.stable_since_ns is None
    transfer.observe(pose, .3, 0., 3)
    transfer.observe(pose, 0., .3, 4)
    assert transfer.stable_since_ns is None
    transfer.tick(5_000_000_002, 0)
    assert transfer.state == "failed"
    assert not transfer.motion_ready


def test_mechanisms_are_ordered_and_invalidation_stops_motion():
    handoff = on_ground()
    assert not handoff.motion_ready
    handoff.deploy(0, 1.)
    assert handoff.mechanism == "separating"
    handoff.tick(0, 230_000_000)
    assert handoff.mechanism == "deploying"
    handoff.tick(0, 500_000_000)
    assert handoff.motion_ready
    handoff.invalidate()
    assert not handoff.motion_ready


def test_deployment_failure_and_timeout_fail_closed():
    for fail, expiry in ((True, 1.), (False, .1)):
        handoff = on_ground()
        handoff.deploy(0, expiry)
        handoff.tick(0, 230_000_000, fail_mechanism=fail)
        assert handoff.mechanism == ("failed" if fail else "timeout")
        assert not handoff.motion_ready


def test_goal_confirmation_requires_fresh_stopped_pose_and_known_tolerance():
    pos, goal = (1., 2., 0.), (1.1, 2., 0.)
    assert goal_reached(pos, 0., 0., 1_000_000_000, 1_100_000_000, goal, .2)
    assert not goal_reached(pos, 0., 0., 1_000_000_000, 1_600_000_001, goal, .2)
    assert not goal_reached(pos, .051, 0., 1_000_000_000, 1_100_000_000, goal, .2)
    assert not goal_reached(pos, 0., 0., 1_000_000_000, 1_100_000_000, goal, None)
    assert not goal_reached(pos, 0., 0., 1_000_000_000, 1_100_000_000, goal, .05)


def test_finish_latch_waits_for_fresh_post_stop_pose_even_when_odometry_precedes_clock():
    finish = FinishConfirmation(1_000_000_000, 5_000_000_000)
    pos = goal = (0., 0., 0.)
    assert finish.check(pos, (1_000_000_000, 0., 0.), 1_000_000_000, 4, goal, .2) == 'waiting'
    assert finish.check(pos, (1_010_000_000, 0., 0.), 1_000_000_000, 4, goal, .2) == 'waiting'
    assert finish.check(pos, (1_010_000_000, .051, 0.), 1_010_000_000, 4, goal, .2) == 'waiting'
    assert finish.check(pos, (1_010_000_000, 0., 0.), 1_010_000_000, 4, goal, .2) == 'confirmed'
    assert finish.check(pos, (1_010_000_000, 0., 0.), 1_010_000_000, 5_000_000_000, goal, .2) == 'timeout'


def test_clock_catchup_cannot_reuse_an_observation_received_before_finish():
    pos = goal = (0., 0., 0.)
    old_observation = (1_010_000_000, 0., 0.)
    finish = FinishConfirmation.at_request(1_000_000_000, old_observation, 7)
    assert finish.deadline_wall_ns == 3_000_000_007
    assert finish.check(pos, old_observation, 1_010_000_000, 8, goal, .2) == 'waiting'
    assert finish.check(pos, old_observation, 1_020_000_000, 9, goal, .2) == 'waiting'
    assert finish.check(pos, (1_020_000_000, 0., 0.), 1_020_000_000, 10, goal, .2) == 'confirmed'
