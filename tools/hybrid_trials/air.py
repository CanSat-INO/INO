"""Run the numerical flight on a Gazebo clock and expose simulated sensors only."""

from pathlib import Path
import math
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/sim_trials"))
from run import prepare, scenario
from sensor_faults import SensorBank


class FlightSurface:
    def __init__(self, field):
        self.field = field

    def surface(self, east, north):
        ox, oy, oz = self.field.release_enu_m
        return self.field.ground_height(ox + east, oy + north) - oz


class Air:
    def __init__(self, spec, field):
        cfg = scenario("crane")
        first_lift_s = 2.
        lift_s = spec["lift_duration_s"]
        cfg["release"]["time_s"] = first_lift_s + lift_s + 1.
        cfg["release"]["height_m"] = spec["height_m"]
        cfg["release"]["lifts"] = [[first_lift_s, first_lift_s + lift_s, spec["height_m"],
                                    min(2., lift_s / 3), min(2., lift_s / 3)]]
        cfg["duration_s"] = cfg["release"]["time_s"] + 30.
        cfg["descent"] = {"wind": {"mean_enu_mps": [spec["wind_east_mps"], spec["wind_north_mps"], 0.]}}
        cfg["faults"] = spec["faults"]
        self.profile, model, self.flight = prepare(cfg, spec["seed"])
        self.flight.field = FlightSurface(field)
        self.yaw = math.radians(model["release_yaw_deg"])
        self.orientation = [0., 0., math.sin(self.yaw / 2), math.cos(self.yaw / 2)]
        self.field = field
        self.bank = SensorBank(cfg["faults"], spec["seed"])
        self.epoch_ns = None
        self.acquired = -1
        self.received = {}
        self.sensors = {}

    def position(self):
        return [float(local) + offset for local, offset in zip(self.flight.position, self.field.release_enu_m)]

    def advance(self, stamp_ns, received_ns):
        if self.epoch_ns is None:
            self.epoch_ns = stamp_ns
        elapsed_ns = stamp_ns - self.epoch_ns
        if elapsed_ns < 0 or elapsed_ns // 1_000_000 - self.acquired > 1000:
            raise ValueError("Gazebo clock discontinuity during numerical flight")
        while (self.acquired + 1) * 1_000_000 <= elapsed_ns:
            self.acquired += 1
            t = self.acquired / 1000.
            self.flight.advance(t)
            gnss = self.field.geographic(*self.position())
            pressure = self.profile["sea_level_pressure_pa"] * (1. - 2.25577e-5 * gnss[2]) ** 5.25588
            self.bank.channels["gnss"].push(t, gnss)
            self.bank.channels["barometer"].push(t, [pressure])
            self.bank.channels["imu"].push(t, self.flight.imu(self.yaw))

        sensors = {}
        for source, target in (("imu", "imu"), ("gnss", "gnss"), ("barometer", "pressure")):
            sample = self.bank.channels[source].read(elapsed_ns / 1e9)
            if not sample["valid"]:
                continue
            serial = sample["serial"]
            if self.received.get(source, (None, None))[0] != serial:
                self.received[source] = (serial, received_ns)
            meta = {"source": "numerical", "valid": True,
                    "stamp_ns": self.epoch_ns + round(sample["stamp_s"] * 1e9),
                    "received_monotonic_ns": self.received[source][1]}
            values = sample["value"]
            if source == "imu":
                a = self.profile["imu_accel_range_mps2"]
                g = self.profile["imu_gyro_range_radps"]
                values = np.clip(values, [-a] * 3 + [-g] * 3, [a] * 3 + [g] * 3).tolist()
                sensors[target] = {**meta, "acceleration_mps2": values[:3], "angular_radps": values[3:],
                                   "orientation_xyzw": self.orientation}
            elif source == "gnss":
                sensors[target] = {**meta, "value": dict(zip(("latitude_deg", "longitude_deg", "altitude_m"),
                                                            map(float, values)))}
            else:
                sensors[target] = {**meta, "value": float(values[0])}
        self.sensors = sensors
