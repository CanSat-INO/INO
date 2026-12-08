"""Hybrid virtual bench, keeping the ground bench and its ROS endpoints alive."""

import argparse
from dataclasses import asdict, replace
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time

from fields import prepare_field, ROOT

sys.path.insert(0, str(ROOT / "ros2_ws/src/ino_mission_sim/tools"))
from module_bench import Bench, ROLES
from air import Air
from handoff import FinishConfirmation, Handoff, Pose

from nav_msgs.msg import Odometry
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data


class HybridBench(Bench):
    def __init__(self, spec, field, log, truth, track_width, radius):
        modes = spec["modes"]
        super().__init__(modes, log, spec["bench_fault"], {}, track_width,
                         field.geographic(*field.goal_enu_m), odom_radius=radius)
        self.air = Air(spec, field)
        self.field = field
        self.truth = truth
        self.handoff = Handoff(timeout_s=10.)
        self.pose_process = None
        self.controller = spec.get("controller", "reference")
        self.start_phase = spec["start_phase"]
        self.started_clock = None
        self.last_step_ns = None
        self.clock_log = None
        self.next_truth_ns = 0
        self.last_state = None
        self.controller_identity = None
        self.last_phase = None
        self.last_ground_pos = None
        self.last_ground_observation = None
        self.goal_tolerance_m = spec.get("goal_tolerance_m")
        self.admitted = False
        self.ready = False
        self.mission_end = None
        self.finish_confirmation = None
        self.create_timer(.05, self.confirm_finish, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.world = spec["world"]
        self.destroy_timer(self.telemetry_timer)
        self.create_subscription(Odometry, "/ground_truth/odom", self.truth_pose, qos_profile_sensor_data)

    @property
    def stamp_ns(self):
        if self.sim_stamp is None:
            return 0
        return self.sim_stamp[0] * 1_000_000_000 + self.sim_stamp[1]

    def clock_update(self, msg):
        previous = self.stamp_ns
        super().clock_update(msg)
        now = self.stamp_ns
        if self.clock_log is not None:
            self.clock_log.write(f'{time.monotonic_ns()},{now}\n')
        if self.started_clock is not None and now < previous:
            self.fail("Gazebo clock reset")
            self.handoff.invalidate()
        if self.mission_end is not None:
            return
        if self.started_clock is None and self.ready:
            self.started_clock = now
        if self.started_clock is None:
            return
        if self.last_step_ns is not None and now - self.last_step_ns < 20_000_000:
            return
        self.last_step_ns = now
        try:
            self.step(now)
        except (ValueError, OSError, RuntimeError) as error:
            self.fail(str(error))

    def step(self, now):
        stage = self.handoff.state
        if stage != "ground":
            if self.start_phase == "power-on":
                self.air.advance(now, time.monotonic_ns())
            if stage == "waiting" and (self.start_phase == "ground" or self.air.flight.phase() == "rest"):
                position = self.field.release_enu_m if self.start_phase == "ground" else self.air.position()
                self.place(Pose(float(position[0]), float(position[1]), float(position[2]) + .012, self.air.yaw), now)
            elif self.pose_process and self.pose_process.poll() is not None:
                out, _ = self.pose_process.communicate()
                self.handoff.acknowledge(self.pose_process.returncode == 0 and bool(re.search(r"(?m)^data: true$", out)), now)
                self.pose_process = None

        self.handoff.tick(now, time.monotonic_ns(), fail_mechanism=self.fault == "deployment_failure")
        if self.handoff.state == "failed":
            self.fail("Gazebo placement or clock did not produce a stationary handoff")
        if self.handoff.mechanism in ("failed", "timeout"):
            self.fail("virtual mechanism " + self.handoff.mechanism)

        phase = self.handoff.state if self.handoff.state != "waiting" else (
            self.air.flight.phase() if self.start_phase == "power-on" else "ground_start")
        if phase != self.last_phase or now >= self.next_truth_ns:
            elapsed = (now - self.started_clock) / 1e9
            position = self.last_ground_pos if phase == "ground" else self.air.position()
            row = {"phase": phase, "stamp_ns": now, "mission_elapsed_s": elapsed,
                   "position_enu_m": position, "mechanism": self.handoff.mechanism,
                   "main_state": self.last_state, "capture_id": self.last_capture_id,
                   "camera_state": self.camera_status["state"],
                   "handoff": self.handoff.state, "motion_ready": self.handoff.motion_ready,
                   "drive_admitted": self.admitted}
            if position is not None:
                row["goal_distance_m"] = math.dist(position[:2], self.field.goal_enu_m[:2])
            if phase == "ground" and self.last_ground_observation is not None:
                speed = self.last_ground_observation[1]
                if math.isfinite(speed):
                    row["speed_mps"] = speed
            if self.handoff.state == "waiting" and self.start_phase == "power-on":
                row["speed_mps"] = math.hypot(*self.air.flight.velocity)
                row["yaw_deg"] = math.degrees(self.air.yaw)
            self.truth.write(json.dumps(row, allow_nan=False) + "\n")
            self.last_phase = phase
            self.next_truth_ns = now + 100_000_000
        self.telemetry()

    def telemetry(self):
        sensors = self.sensors.copy() if self.handoff.state == "ground" else self.air.sensors.copy()
        ground = self.handoff.state == "ground"
        gnss = sensors.get("gnss")
        if ground and gnss and gnss.get("valid") is True:
            altitude = gnss["value"]["altitude_m"]
            pressure = self.air.profile["sea_level_pressure_pa"] * (1 - 2.25577e-5 * altitude) ** 5.25588
            sensors["pressure"] = {**gnss, "source": "numerical", "value": pressure}
        self.send("main", "sensors", sensors=sensors, deployment=self.deployment,
                  drive_status=self.drive_status, camera_status=self.camera_snapshot(),
                  goal_wgs84=self.goal, last_capture_id=self.last_capture_id, drive_settings=self.drive_settings,
                  control_sim_ns=self.stamp_ns)
        if self.modes["drive"] == "external" and ground:
            self.send("drive", "drive_settings", drive_settings=self.drive_settings,
                      encoder=self.sensors.get("encoder"), track_odometry=self.track_samples)
        if self.modes["camera"] == "external":
            self.send("camera", "camera_status", camera_status=self.camera_snapshot())
        if self.modes["station"] != "disabled":
            self.send("station", "telemetry", sensors=sensors)

    def place(self, pose, stamp):
        if not math.isfinite(self.field.ground_height(pose.east_m, pose.north_m)):
            raise ValueError("numerical landing outside field")
        self.handoff.begin(pose, stamp)
        request = ('name: "cansat", position: {'
                   f'x: {pose.east_m}, y: {pose.north_m}, z: {pose.up_m}'
                   '}, orientation: {'
                   f'z: {math.sin(pose.yaw_rad / 2)}, w: {math.cos(pose.yaw_rad / 2)}'
                   '}')
        self.pose_process = subprocess.Popen(["gz", "service", "-s", f"/world/{self.world}/set_pose",
                                              "--reqtype", "gz.msgs.Pose", "--reptype", "gz.msgs.Boolean",
                                              "--timeout", "8000", "--req", request],
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.send("station", "handoff_requested", pose=asdict(pose), stamp_ns=stamp)

    def truth_pose(self, msg):
        stamp = msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec
        pt, q = msg.pose.pose.position, msg.pose.pose.orientation
        speed, omega = msg.twist.twist.linear, msg.twist.twist.angular
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        self.ready = True
        self.last_ground_pos = [pt.x, pt.y, pt.z]
        self.last_ground_observation = (stamp, math.hypot(speed.x, speed.y, speed.z),
                                        math.hypot(omega.x, omega.y, omega.z))
        self.handoff.observe(Pose(pt.x, pt.y, pt.z, yaw), math.hypot(speed.x, speed.y, speed.z),
                             math.hypot(omega.x, omega.y, omega.z), stamp)

    def receive(self, role, msg):
        if self.mission_end is not None:
            return
        if role != "main":
            if role in ("drive", "camera") and self.modes[role] == "external":
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    data = None
                if (isinstance(data, dict) and data.get("kind") == "status"
                        and data.get("detail") == "NotImplemented"
                        and self.count_publishers(f"/bench/{role}/output") == 1):
                    self.fail(f"External {role} is NotImplemented; see {role}.log")
                    return
            return super().receive(role, msg)
        try:
            if self.count_publishers("/bench/main/output") != 1:
                raise ValueError("hybrid Main requires exactly one output publisher")
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                raise ValueError("expected Main output object")
            status = data.get("mission_status")
            if not isinstance(status, dict) or status.get("bench_boot_id") != self.boot_id:
                raise ValueError("invalid hybrid Main state or boot")
            identity = (status.get("controller_pid"), status.get("controller_boot"),
                        status.get("controller_generation"))
            if any(type(v) is not int or v < 0 for v in identity):
                raise ValueError("invalid Controller identity")
            if self.controller_identity is None:
                self.controller_identity = identity
            elif identity != self.controller_identity:
                self.fail("Main Controller process or state was reset")
                return
            state = status.get("state")
            if type(state) is not int or not 0 <= state <= 12:
                raise ValueError("invalid hybrid Main state")
            if state != self.last_state:
                self.send("station", "main_state", state=state, stamp_ns=self.stamp_ns,
                          controller_pid=status.get("controller_pid"), controller_boot=status.get("controller_boot"),
                          controller_generation=status.get("controller_generation"))
                self.last_state = state
            if status.get("blocked"):
                self.send("station", "blocked_request", detail=status["blocked"], stamp_ns=self.stamp_ns)
            kind = data.get("kind")
            if self.finish_confirmation is not None:
                return
            if kind == "status" and self.controller == "sdk" and data.get("detail") == "NotImplemented":
                self.fail("SDK Main is NotImplemented; implement cansat/development/src/MainScaffold.cpp")
                return
            if kind == "stop" and self.controller == "sdk" and data.get("reason") in ("safe", "emergency"):
                self.main_drive_deadline(data)
                self.fail("SDK Main requested " + data["reason"] + " stop")
                return
            if kind == "status":
                return
            if kind == "capture" and self.handoff.state != "ground":
                raise ValueError("capture requires Gazebo ground handoff")
            if kind == "stop" and data.get("reason") == "finished":
                self.main_drive_deadline(data)
                self.stop_motion()
                if not self.handoff.motion_ready or not self.admitted:
                    raise ValueError("Main reported finish before an admitted ground drive")
                self.finish_confirmation = FinishConfirmation.at_request(
                    self.stamp_ns, self.last_ground_observation, time.monotonic_ns())
                self.send("station", "goal_confirmation_pending", stamp_ns=self.stamp_ns,
                          observation_cutoff_ns=self.finish_confirmation.observation_cutoff_ns)
                return
            super().receive(role, msg)
        except (ValueError, TypeError, KeyError) as error:
            self.stop_motion()
            self.send("station", "blocked_request", detail=str(error), stamp_ns=self.stamp_ns)

    def confirm_finish(self):
        if self.finish_confirmation is None or self.mission_end is not None:
            return
        self.stop_motion()
        result = self.finish_confirmation.check(
            self.last_ground_pos, self.last_ground_observation, self.stamp_ns,
            time.monotonic_ns(), self.field.goal_enu_m, self.goal_tolerance_m)
        if not self.handoff.motion_ready or result == 'timeout':
            self.fail("finished without fresh stopped goal confirmation")
        elif result == 'confirmed':
            reason = "controller finished and ground truth confirmed goal"
            self.mission_end = ("completed", reason)
            self.send("station", "hybrid_terminal", status="completed", reason=reason)

    def request_deployment(self, data):
        self.main_drive_deadline(data)
        timeout_ms = data.get("timeout_ms")
        request = data.get("request_id")
        if (self.last_state not in (4, 5) or type(request) is not int or request <= 0
                or type(timeout_ms) is not int or not 0 < timeout_ms <= 30000
                or self.modes["drive"] == "disabled" or not self.nav_ready()):
            raise ValueError("deployment requires Main landing decision, valid request, and ground sensors")
        self.handoff.deploy(time.monotonic_ns(), timeout_ms / 1000)
        self.send("station", "mechanism_request", request_id=request, state=self.handoff.mechanism,
                  stamp_ns=self.stamp_ns)

    def deployment_tick(self):
        state = self.handoff.mechanism
        if state != self.deployment:
            self.deployment = state
            self.send("station", "mechanism_state", state=state, stamp_ns=self.stamp_ns)

    def external_motion_ready(self):
        return (self.finish_confirmation is None and self.handoff.motion_ready
                and self.mission_end is None and super().external_motion_ready())

    def command(self, data):
        moving = data["linear_mps"] != 0 or data["angular_radps"] != 0
        if moving and (self.finish_confirmation is not None or not self.handoff.motion_ready
                       or self.mission_end is not None or not self.nav_ready()):
            raise ValueError("drive blocked until independent handoff, mechanisms and navigation are ready")
        super().command(data)
        if moving and not self.admitted:
            self.send("station", "drive_admitted", stamp_ns=self.stamp_ns)
            self.admitted = True

    def fail(self, reason):
        if self.mission_end is None:
            self.mission_end = ("failed", reason)
            self.handoff.invalidate()
            self.stop_motion()
            self.send("drive", "stop", reason="safe")
            self.send("station", "hybrid_terminal", status="failed", reason=reason)

    def destroy_node(self):
        if self.pose_process and self.pose_process.poll() is None:
            self.pose_process.terminate()
            try:
                self.pose_process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.pose_process.kill()
                self.pose_process.wait()
        return super().destroy_node()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("spec", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("track_width", type=float)
    parser.add_argument("radius", type=float)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    field = prepare_field(spec["field"], args.out)
    if "goal_enu_m" in spec:
        goal = spec["goal_enu_m"]
        if (not isinstance(goal, list) or len(goal) != 3 or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in goal)):
            parser.error("goal_enu_m must contain three finite coordinates")
        field = replace(field, goal_enu_m=tuple(goal))
    if set(spec["modes"]) != set(ROLES):
        parser.error("expected full bench role configuration")
    rclpy.init()
    with (args.out / "module-events.jsonl").open("x", buffering=1) as log, (args.out / "mission-truth.jsonl").open("x", buffering=1) as truth:
        node = HybridBench(spec, field, log, truth, args.track_width, args.radius)
        try:
            with (args.out / "bench-clock.csv").open("x", buffering=1) as clock:
                clock.write("wall_monotonic_ns,simulation_ns\n")
                node.clock_log = clock
                rclpy.spin(node)
        except (KeyboardInterrupt, ExternalShutdownException):
            pass
        finally:
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == "__main__":
    main()
