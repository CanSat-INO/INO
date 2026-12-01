"""Numerical backend composition. No controller or ROS dependency."""

from dataclasses import dataclass
import math
from typing import Protocol

import numpy as np

from descent_dynamics import Descent, GRAVITY


@dataclass(frozen=True)
class Plane:
    z_m: float

    def surface(self, _east_m, _north_m):
        return self.z_m


class ReleaseProfile(Protocol):
    time_s: float | None
    height_m: float

    def suspended(self, time_s: float): ...

    def phase(self, time_s: float) -> str: ...


@dataclass(frozen=True)
class Lift:
    start_s: float
    end_s: float
    height_m: float
    ramp_up_s: float
    ramp_down_s: float

    def sample(self, t):
        elapsed = t - self.start_s
        duration = self.end_s - self.start_s
        speed = self.height_m / (duration - (self.ramp_up_s + self.ramp_down_s) / 2)
        if elapsed <= 0:
            return 0., 0., 0.
        if elapsed >= duration:
            return self.height_m, 0., 0.
        if elapsed < self.ramp_up_s:
            acceleration = speed / self.ramp_up_s
            return acceleration * elapsed**2 / 2, acceleration * elapsed, acceleration
        remaining = duration - elapsed
        if remaining < self.ramp_down_s:
            acceleration = speed / self.ramp_down_s
            return self.height_m - acceleration * remaining**2 / 2, acceleration * remaining, -acceleration
        return speed * (elapsed - self.ramp_up_s / 2), speed, 0.


@dataclass(frozen=True)
class Crane:
    time_s: float | None
    height_m: float
    sway_m: float
    sway_hz: float
    ground_z_m: float = 0.
    lifts: tuple[Lift, ...] = ()

    def phase(self, t):
        if not self.lifts:
            return "aloft_wait"
        if t < self.lifts[0].start_s:
            return "ground_wait"
        for lift in self.lifts:
            if t < lift.start_s:
                return "ascent_pause"
            if t < lift.end_s:
                return "ascent"
        return "aloft_wait"

    def suspended(self, t):
        omega = 2 * math.pi * self.sway_hz
        z, vz, az = self.height_m, 0., 0.
        if self.lifts:
            samples = [lift.sample(t) for lift in self.lifts]
            z = self.ground_z_m + sum(sample[0] for sample in samples)
            vz, az = (sum(sample[i] for sample in samples) for i in (1, 2))
        x = self.sway_m * math.sin(omega * t)
        vx = self.sway_m * omega * math.cos(omega * t)
        ax = -omega**2 * x
        if self.lifts:
            elapsed = t - self.lifts[0].start_s
            if elapsed <= 0:
                x = vx = ax = 0.
            elif elapsed < 1.:
                ramp = elapsed**2 * (3 - 2 * elapsed)
                slope = 6 * elapsed * (1 - elapsed)
                ax = ramp * ax + 2 * slope * vx + (6 - 12 * elapsed) * x
                vx = ramp * vx + slope * x
                x *= ramp
        return (np.array([x, 0., z]),
                np.array([vx, 0., vz]),
                np.array([ax, 0., az]))


class NumericalFlight:
    """Backend boundary: advance to trial time, expose model state to sensors/evaluator."""

    def __init__(self, config, release: ReleaseProfile, field, contact):
        self.flight = Descent(config)
        self.release = release
        self.field = field
        self.contact = contact
        self.time_s = 0.
        self.contact_at = None
        self.rest_at = None
        self.released_at = None
        self.impact_speed = 0.
        self.position, self.velocity, self.acceleration = release.suspended(0.)

    def advance(self, target):
        while self.time_s < target - 1e-12:
            boundary = self.release.time_s if self.released_at is None else None
            end = min(target, self.time_s + .005)
            if boundary is not None and self.time_s < boundary < end:
                end = boundary
            if self.released_at is None:
                self.position, self.velocity, self.acceleration = self.release.suspended(end)
                if boundary is not None and end == boundary:
                    self.released_at = boundary
                    self.flight.velocity += self.velocity
            elif self.contact_at is None:
                dt = end - self.time_s
                previous = self.position.copy()
                ground = self.field.surface(*previous[:2])
                self.velocity, self.acceleration = self.flight.advance(
                    end - self.released_at, dt, previous[2] - ground)
                self.position += self.velocity * dt
                if self.contact["enabled"] and self.position[2] <= ground:
                    fraction = (previous[2] - ground) / (previous[2] - self.position[2])
                    self.contact_at = float(self.time_s + fraction * dt)
                    self.position = previous + fraction * (self.position - previous)
                    self.impact_speed = max(0., -float(self.velocity[2]))
                    self.rest_at = self.contact_at + self.contact["settle_s"]
                    self.post_contact(end)
            else:
                self.post_contact(end)
            self.time_s = end

    def phase(self):
        if self.released_at is None:
            return self.release.phase(self.time_s)
        if self.contact_at is None:
            return "descent_" + self.flight.stage
        return "rest" if self.time_s >= self.rest_at else "post_contact"

    def post_contact(self, t):
        elapsed = t - self.contact_at
        ground = self.field.surface(*self.position[:2])
        self.velocity[:] = 0.
        self.acceleration[:] = 0.
        if t >= self.rest_at:
            self.position[2] = ground
            return
        rebound = self.impact_speed * self.contact["restitution"]
        bounce = max(0., rebound * elapsed - 4.905 * elapsed**2)
        omega = 2 * math.pi * 5
        damping = 5.
        envelope = self.contact["ring_m"] * math.exp(-damping * elapsed)
        self.position[2] = ground + bounce + envelope * (1 - math.cos(omega * elapsed))
        self.velocity[2] = envelope * (omega * math.sin(omega * elapsed)
                                       - damping * (1 - math.cos(omega * elapsed)))
        self.acceleration[2] = envelope * (
            omega**2 * math.cos(omega * elapsed) - 2 * damping * omega * math.sin(omega * elapsed)
            + damping**2 * (1 - math.cos(omega * elapsed)))
        if bounce:
            self.velocity[2] += rebound - 9.81 * elapsed
            self.acceleration[2] -= 9.81

    def imu(self, yaw_rad):
        from descent_dynamics import world_to_body
        acceleration = self.acceleration.copy()
        pulse_s = self.contact.get("impact_pulse_s", .035)
        if self.contact_at is not None and 0 <= self.time_s - self.contact_at < pulse_s:
            # Sensor-only, rectangular impact pulse; no rigid-body contact solver.
            acceleration[2] += self.impact_speed * (1 + self.contact["restitution"]) / pulse_s
        return [*world_to_body(acceleration - GRAVITY, yaw_rad), 0., 0., 0.]
