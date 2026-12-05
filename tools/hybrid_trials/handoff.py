"""Independent physical handoff and mechanism safety for hybrid missions."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Pose:
    east_m: float
    north_m: float
    up_m: float
    yaw_rad: float


class Handoff:
    """Hold motion until a fresh Gazebo observation confirms a stationary pose."""

    def __init__(self, timeout_s=4., settle_s=.25):
        self.timeout_s = timeout_s
        self.settle_s = settle_s
        self.state = "waiting"
        self.target = None
        self.requested_ns = None
        self.acknowledged_ns = None
        self.stable_since_ns = None
        self.mechanism = "undeployed"
        self.mechanism_due_ns = None
        self.mechanism_deadline_ns = None

    def begin(self, target, stamp_ns):
        if self.state != "waiting" or not all(map(math.isfinite, vars(target).values())):
            raise ValueError("invalid or duplicate Gazebo handoff request")
        self.target = target
        self.requested_ns = stamp_ns
        self.state = "placing"

    def acknowledge(self, accepted, stamp_ns):
        if self.state != "placing" or stamp_ns < self.requested_ns:
            return
        self.state = "settling" if accepted else "failed"
        self.acknowledged_ns = stamp_ns

    def observe(self, pose, speed_mps, angular_radps, stamp_ns):
        if self.state != "settling" or stamp_ns <= self.acknowledged_ns:
            return
        if (not math.isfinite(speed_mps) or not math.isfinite(angular_radps)
                or not all(map(math.isfinite, vars(pose).values()))):
            self.stable_since_ns = None
            return
        t = self.target
        distance = math.hypot(pose.east_m - t.east_m, pose.north_m - t.north_m, pose.up_m - t.up_m)
        yaw_error = math.remainder(pose.yaw_rad - t.yaw_rad, math.tau)
        if distance > .06 or abs(yaw_error) > .1 or speed_mps > .05 or angular_radps > .12:
            self.stable_since_ns = None
            return
        if self.stable_since_ns is None:
            self.stable_since_ns = stamp_ns
        if stamp_ns - self.stable_since_ns >= self.settle_s * 1e9:
            self.state = "ground"

    def deploy(self, now_ns, timeout_s):
        if self.state != "ground" or self.mechanism != "undeployed":
            raise ValueError("deployment requires confirmed rest and Gazebo handoff")
        self.mechanism = "separating"
        self.mechanism_due_ns = now_ns + 230_000_000
        self.mechanism_deadline_ns = now_ns + timeout_s * 1e9

    def tick(self, sim_ns, steady_ns, *, fail_mechanism=False):
        if self.state in ("placing", "settling") and sim_ns - self.requested_ns > self.timeout_s * 1e9:
            self.state = "failed"
        if self.mechanism not in ("separating", "deploying"):
            return
        if steady_ns >= self.mechanism_deadline_ns:
            self.mechanism = "timeout"
        elif steady_ns >= self.mechanism_due_ns:
            if fail_mechanism:
                self.mechanism = "failed"
            elif self.mechanism == "separating":
                self.mechanism = "deploying"
                self.mechanism_due_ns += 270_000_000
            else:
                self.mechanism = "deployed"

    def invalidate(self):
        self.state = "failed"
        self.mechanism = "failed"

    @property
    def motion_ready(self):
        return self.state == "ground" and self.mechanism == "deployed"


def goal_reached(position, speed, angular, observed_ns, now_ns, goal, tolerance):
    """Evaluation-only completion check; an unknown tolerance cannot pass."""
    if (position is None or goal is None or observed_ns is None or
            tolerance is None or not math.isfinite(tolerance) or tolerance <= 0 or
            not all(math.isfinite(x) for x in (*position, *goal, speed, angular)) or
            not 0 <= now_ns - observed_ns <= 500_000_000):
        return False
    return (math.hypot(position[0] - goal[0], position[1] - goal[1]) <= tolerance
            and abs(speed) <= .05 and abs(angular) <= .12)


@dataclass(frozen=True)
class FinishConfirmation:
    """Require a stopped observation after the accepted Main finish command."""
    observation_cutoff_ns: int
    deadline_wall_ns: int

    @classmethod
    def at_request(cls, sim_ns, observation, wall_ns):
        # Odometry and clock arrive independently. A previously received
        # observation can be ahead of the clock at the point we latch stop.
        cutoff = max(sim_ns, observation[0]) if observation is not None else sim_ns
        return cls(cutoff, wall_ns + 3_000_000_000)

    def check(self, position, observation, sim_ns, wall_ns, goal, tolerance):
        if wall_ns >= self.deadline_wall_ns:
            return 'timeout'
        if observation is None:
            return 'waiting'
        observed_ns, linear, angular = observation
        if observed_ns <= self.observation_cutoff_ns:
            return 'waiting'
        if goal_reached(position, linear, angular, observed_ns, sim_ns, goal, tolerance):
            return 'confirmed'
        return 'waiting'
