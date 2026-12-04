"""Provisional module exchange on a local, isolated virtual ROS domain."""
import argparse
from collections import OrderedDict
import json
import math
from pathlib import Path
import time
import secrets

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock as ClockMessage
from sensor_msgs.msg import Imu, NavSatFix, NavSatStatus
from std_msgs.msg import String
from std_srvs.srv import Trigger


ROLES = ('main', 'camera', 'drive', 'vision', 'station')
PRESETS = {
    'main': ('external', 'mock', 'mock', 'disabled', 'disabled'),
    'camera': ('mock', 'external', 'mock', 'disabled', 'disabled'),
    'drive': ('mock', 'mock', 'external', 'disabled', 'disabled'),
    'vision': ('mock', 'mock', 'disabled', 'external', 'disabled'),
    'all': ('mock', 'mock', 'mock', 'disabled', 'mock'),
    'station': ('mock', 'mock', 'disabled', 'disabled', 'mock'),
}


class Bench(Node):
    def __init__(self, modes, log, fault, manual_sensors, track_separation=None, goal=None, allow_external_deploy=False, odom_radius=None):
        super().__init__('ino_module_bench')
        self.modes = modes
        self.log = log
        self.fault = fault
        self.counter = 0
        self.boot_id = secrets.randbits(63) or 1
        self.started_ns = time.monotonic_ns()
        self.retained = OrderedDict()
        self.pending = None
        self.capture_job = None
        self.sim_stamp = None
        self.last_capture_id = 0
        self.expiries = {}
        self.last_motor_id = 0
        self.main_session = None
        self.main_sequence = 0
        self.main_sent_ns = 0
        self.main_stop_latched = False
        self.motion_deadline = None
        self.delayed_motor = None
        self.clock_progress_ns = None
        self.retired_main = set()
        self.drive_status = None
        self.camera_status = {'capture_id': 0, 'state': 'pending', 'station_received': False}
        self.held = set()
        self.allow_external_deploy = allow_external_deploy
        self.goal = goal
        self.drive_settings = dict(track_width_m=track_separation, max_linear_mps=.2, max_angular_radps=.5,
                                   simulated_odometry_radius_m=odom_radius)
        self.track_samples = {}
        self.deployment = 'undeployed'
        self.deployment_due = None
        self.sensors = manual_sensors.copy()
        self.events = self.create_publisher(String, '/bench/events', 20)
        self.inputs = {role: self.create_publisher(String, f'/bench/{role}/input', 20)
                       for role in ROLES if modes[role] == 'external'}
        for role in self.inputs:
            self.create_subscription(String, f'/bench/{role}/output',
                                     lambda msg, role=role: self.receive(role, msg), 20)
        if modes['main'] == 'mock':
            self.create_subscription(String, '/bench/scenario',
                                     lambda msg: self.receive('main', msg), 20)
        self.capture = self.create_client(Trigger, '/virtual/capture')
        self.motion = (self.create_publisher(Twist, '/cmd_vel', 10)
                       if modes['drive'] != 'disabled' else None)
        self.create_subscription(ClockMessage, '/clock', self.clock_update, qos_profile_sensor_data)
        self.create_subscription(Imu, '/ground/imu', self.imu, qos_profile_sensor_data)
        self.create_subscription(Odometry, '/ground/encoder_odom', self.encoder, qos_profile_sensor_data)
        for side in ('left', 'right'):
            self.create_subscription(Odometry, f'/ground/{side}_track_odom',
                                     lambda msg, *, side=side: self.track_sample(side, msg),
                                     qos_profile_sensor_data)
        self.create_subscription(NavSatFix, '/ground/gnss', self.gnss, qos_profile_sensor_data)
        self.telemetry_timer = self.create_timer(0.2, self.telemetry)
        self.create_timer(0.25, self.capture_tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.create_timer(0.025, self.motion_tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.create_timer(0.1, self.deployment_tick, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def clock_update(self, msg):
        stamp = (msg.clock.sec, msg.clock.nanosec)
        if stamp != self.sim_stamp:
            self.clock_progress_ns = time.monotonic_ns()
        reset = self.sim_stamp is not None and stamp < self.sim_stamp
        if reset:
            self.expiries.clear()
            self.delayed_motor = None
            self.track_samples.clear()
            self.boot_id = secrets.randbits(63) or 1
            self.started_ns = time.monotonic_ns()
            self.main_sequence = 0
            self.main_sent_ns = 0
            self.drive_status = None
            self.motion_deadline = None
            self.main_stop_latched = False
            self.deployment = 'undeployed'
            self.deployment_due = None
            for key in ('imu', 'encoder', 'gnss'):
                if self.sensors.get(key, {}).get('source') == 'manual_fixture':
                    continue
                self.sensors.pop(key, None)
            if self.motion is not None:
                self.motion.publish(Twist())
        if reset and self.capture_job:
            capture_id, _, _ = self.capture_job
            if self.pending is not None:
                self.capture.remove_pending_request(self.pending)
                self.pending = None
            self.capture_job = None
            self.capture_state(capture_id, 'failed')
            self.send('main', 'error', capture_id=capture_id, detail='simulation clock reset')
        self.sim_stamp = stamp

    def imu(self, msg):
        self.sensors['imu'] = {'source': 'gazebo', 'frame': msg.header.frame_id,
            'stamp_ns': msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec,
            'received_monotonic_ns': time.monotonic_ns(),
            'orientation_xyzw': [msg.orientation.x, msg.orientation.y, msg.orientation.z, msg.orientation.w]
                if msg.orientation_covariance[0] != -1 else None,
            'acceleration_mps2': [msg.linear_acceleration.x, msg.linear_acceleration.y, msg.linear_acceleration.z],
            'angular_radps': [msg.angular_velocity.x, msg.angular_velocity.y, msg.angular_velocity.z]}

    def gnss(self, msg):
        if self.sensors.get('gnss', {}).get('source') == 'manual_fixture':
            return
        geo = [msg.latitude, msg.longitude, msg.altitude]
        valid = (msg.status.status >= NavSatStatus.STATUS_FIX and all(map(math.isfinite, geo))
                 and abs(geo[0]) <= 90 and abs(geo[1]) <= 180)
        self.sensors['gnss'] = {'source': 'gazebo_navsat', 'valid': valid,
            'value': dict(zip(('latitude_deg', 'longitude_deg', 'altitude_m'), geo)) if valid else None,
            'stamp_ns': msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec,
            'received_monotonic_ns': time.monotonic_ns()}

    def encoder(self, msg):
        self.sensors['encoder'] = {'source': 'gazebo_track_odometry', 'forward_mps': msg.twist.twist.linear.x,
            'received_monotonic_ns': time.monotonic_ns(),
            'stamp_ns': msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec}

    def track_sample(self, side, msg):
        velocity = msg.twist.twist.linear.x
        distance = msg.pose.pose.position.x
        if not all(map(math.isfinite, (velocity, distance))):
            self.track_samples.pop(side, None)
            return
        self.track_samples[side] = {
            'source': 'gazebo_track_controller',
            'stamp_ns': msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec,
            'received_monotonic_ns': time.monotonic_ns(),
            'belt_mps': velocity, 'integrated_belt_m': distance,
        }

    def telemetry(self):
        self.send('main', 'sensors', sensors=self.sensors.copy(), deployment=self.deployment,
                  drive_status=self.drive_status, camera_status=self.camera_snapshot(),
                  goal_wgs84=self.goal, last_capture_id=self.last_capture_id,
                  drive_settings=self.drive_settings)
        if self.modes['drive'] == 'external':
            self.send('drive', 'drive_settings', drive_settings=self.drive_settings,
                      encoder=self.sensors.get('encoder'), track_odometry=self.track_samples)
        if self.modes['camera'] == 'external':
            self.send('camera', 'camera_status', camera_status=self.camera_snapshot())
        if self.modes['station'] != 'disabled':
            self.send('station', 'telemetry', sensors=self.sensors.copy())

    def camera_snapshot(self):
        if self.modes['camera'] == 'disabled':
            return None
        return {**self.camera_status, 'free_slots': 8 - len(self.retained),
                'ready': self.capture.service_is_ready() and self.capture_job is None and len(self.retained) < 8}

    def send(self, role, kind, **data):
        channel = 'twelite' if role == 'station' else ('ros' if role == 'vision' else 'can')
        if kind == 'image_transfer':
            channel = 'wifi'
        payload = {'version': 1, 'role': role, 'kind': kind, 'channel': channel,
                   'wall_ns': time.time_ns(), 'bench_boot_id': self.boot_id,
                   'bench_started_ns': self.started_ns, 'bench_sent_ns': time.monotonic_ns(), **data}
        msg = String(data=json.dumps(payload, allow_nan=False))
        self.log.write(msg.data + '\n')
        self.events.publish(msg)
        if kind not in ("telemetry", "sensors", "drive_request", "drive_settings", "camera_status"):
            print(msg.data, flush=True)
        if role in self.inputs:
            self.inputs[role].publish(msg)

    def receive(self, role, msg):
        try:
            source = '/bench/scenario' if role == 'main' and self.modes[role] == 'mock' else f'/bench/{role}/output'
            if self.count_publishers(source) != 1:
                raise ValueError('exactly one publisher is required for ' + source)
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                raise ValueError('expected JSON object')
            kind = data.get('kind')
            if role == 'main' and kind == 'capture':
                self.request_capture(data.get('capture_id'), data.get('timeout_ms', 15000))
            elif role == 'main' and kind == 'deploy':
                self.request_deployment(data)
            elif role == 'main' and kind == 'drive':
                deadline = self.main_drive_deadline(data) if self.modes['main'] == 'external' else None
                self.request_drive(data, deadline)
            elif role == 'main' and kind == 'stop':
                if self.modes['main'] == 'external':
                    self.main_drive_deadline(data)
                reason = data.get('reason', 'normal')
                if reason not in ('normal', 'input_lost', 'safe', 'emergency', 'finished'):
                    raise ValueError('unknown stop reason')
                self.main_stop_latched |= reason in ('safe', 'emergency', 'finished')
                self.stop_motion()
                self.send('drive', 'stop', reason=reason)
            elif role == 'drive' and kind == 'motor':
                if self.fault == 'drop_drive_ack':
                    return
                if self.fault == 'delay_drive_ack':
                    if self.delayed_motor is None:
                        self.delayed_motor = (time.monotonic() + .30, data)
                    return
                self.motor_reply(data)
            elif role == 'camera' and kind == 'capture_failed':
                capture_id = data['capture_id']
                if type(capture_id) is not int or capture_id not in self.retained or capture_id in self.held:
                    raise ValueError('unknown or already held capture')
                self.capture_state(capture_id, 'failed')
                self.send('main', 'error', capture_id=capture_id, detail='Camera rejected pair')
            elif role == 'camera' and kind == 'image_retained':
                capture_id = data['capture_id']
                if type(capture_id) is not int or capture_id not in self.retained:
                    raise ValueError('unknown or released capture')
                if capture_id not in self.held:
                    self.held.add(capture_id)
                    self.capture_state(capture_id, 'held')
                    self.send('main', 'image_retained', capture_id=capture_id)
                    self.transfer(capture_id)
            elif role == 'main' and kind == 'release_capture':
                self.retained.pop(data['capture_id'], None)
                self.held.discard(data['capture_id'])
            elif kind == 'status':
                self.send('station', 'module_status', module=role, detail=str(data.get('detail', '')))
            else:
                raise ValueError('unsupported operation')
        except (ValueError, TypeError, KeyError) as error:
            if role in ('main', 'drive') and self.motion is not None:
                self.stop_motion()
            self.send('main', 'error', module=role, detail=str(error))

    def motor_reply(self, data):
        request_id = data.get('request_id')
        if type(request_id) is not int:
            raise ValueError('expected integer motor request ID')
        expiry, issued = self.expiries.pop(request_id, (0, 0))
        if request_id <= self.last_motor_id or time.monotonic() >= expiry:
            self.send('main', 'error', detail='expired or unknown motor request')
            return
        scoped = data.get('bench_boot_id') == self.boot_id and data.get('request_issued_ns') == issued
        if not scoped and (self.modes['main'] == 'external' or 'bench_boot_id' in data):
            raise ValueError('motor reply belongs to an incompatible request session')
        if self.modes['main'] == 'external':
            if not self.external_motion_ready():
                raise ValueError('Main permit or navigation expired')
            self.motion_deadline = expiry
        self.command(data)
        self.last_motor_id = request_id

    def motion_tick(self):
        if self.delayed_motor is not None and time.monotonic() >= self.delayed_motor[0]:
            _, data = self.delayed_motor
            self.delayed_motor = None
            # Delay exceeds the 250 ms request lease. The same gate handles it.
            try:
                self.motor_reply(data)
            except (ValueError, TypeError, KeyError) as error:
                self.stop_motion()
                self.send('main', 'error', module='drive', detail=str(error))
        if self.motion_deadline is not None and (time.monotonic() >= self.motion_deadline or not self.external_motion_ready()):
            self.stop_motion()

    def stop_motion(self):
        self.expiries.clear()
        self.delayed_motor = None
        self.motion_deadline = None
        if self.motion is not None:
            self.command({'linear_mps': 0, 'angular_radps': 0})

    def main_drive_deadline(self, data):
        now = time.monotonic_ns()
        protocol, mission, sender, receiver, sequence, issued, lifetime = (
            data[key] for key in ('protocol', 'mission', 'sender_boot', 'receiver_boot',
                                  'sequence', 'issued_ns', 'valid_for_ms'))
        if (any(type(value) is not int for value in (protocol, mission, sender, receiver, sequence, issued, lifetime))
                or protocol != 1 or mission != 1 or receiver != self.boot_id or sender <= 0
                or sequence <= 0 or not 0 < lifetime <= 300 or not self.started_ns <= issued <= now
                or now - issued >= lifetime * 1_000_000 or issued < self.main_sent_ns
                or sender in self.retired_main):
            raise ValueError('invalid Main command session, sequence or lifetime')
        if sender != self.main_session:
            if self.main_session is not None:
                self.retired_main.add(self.main_session)
                self.stop_motion()
            self.main_session = sender
            self.main_sequence = 0
        if sequence <= self.main_sequence:
            raise ValueError('duplicate or out-of-order Main command')
        self.main_sequence = sequence
        self.main_sent_ns = issued
        return (issued + lifetime * 1_000_000) / 1e9

    def request_deployment(self, data):
        if self.modes['drive'] != 'mock' and not (self.allow_external_deploy and self.modes['drive'] == 'external'):
            raise ValueError('logical deployment requires Mock Drive')
        if self.modes['main'] == 'external':
            self.main_drive_deadline(data)
            fixture = self.sensors.get('mechanism', {})
            conditions = fixture.get('value', {})
            if (fixture.get('valid') is not True or not isinstance(conditions, dict)
                    or any(conditions.get(key) is not True for key in ('release_confirmed', 'landing_confirmed'))):
                raise ValueError('external deployment requires bench mechanism fixture')
        if data.get('release_confirmed') is not True or data.get('landing_confirmed') is not True:
            raise ValueError('logical deployment requires confirmed release and landing fixtures')
        if self.deployment != 'undeployed':
            raise ValueError('deployment has already been requested')
        self.deployment = 'deploying'
        self.deployment_due = time.monotonic() + 0.5
        self.send('main', 'deployment', state=self.deployment, source='logical_fixture')

    def deployment_tick(self):
        if self.deployment_due is None or time.monotonic() < self.deployment_due:
            return
        self.deployment_due = None
        self.deployment = 'failed' if self.fault == 'deployment_failure' else 'deployed'
        self.send('main', 'deployment', state=self.deployment, source='logical_fixture')

    def request_drive(self, data, deadline=None):
        if self.motion is None:
            return
        if deadline is not None:
            if not self.external_motion_ready():
                raise ValueError('Main motion requires logical deployment and fresh navigation inputs')
            for key, limit in (('linear_mps', .2), ('angular_radps', .5)):
                value = data[key]
                if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit:
                    raise ValueError('Main speed exceeds virtual gate limits')
        if self.fault == 'motor_stop':
            self.motion.publish(Twist())
            self.send('main', 'error', detail='simulated motor stop')
            return
        if self.modes['drive'] == 'mock':
            self.motion_deadline = deadline
            self.command(data)
        elif self.modes['drive'] == 'external':
            self.counter += 1
            now = time.monotonic()
            self.expiries = {key: request for key, request in self.expiries.items() if request[0] > now}
            expires = min(now + 0.25, deadline) if deadline is not None else now + 0.25
            issued = time.monotonic_ns()
            if self.fault == 'stale_cmd':
                issued -= 300_000_000
            self.expiries[self.counter] = expires, issued
            payload = dict(request_id=self.counter, boot_id=self.boot_id,
                           started_ns=self.started_ns, issued_ns=issued,
                           linear_mps=data['linear_mps'], angular_radps=data['angular_radps'],
                           encoder=self.sensors.get('encoder'), drive_settings=self.drive_settings,
                           track_odometry=self.track_samples)
            self.send('drive', 'drive_request', **payload)
            if self.fault == 'duplicate_cmd':
                self.send('drive', 'drive_request', **payload)

    def external_motion_ready(self):
        return (self.deployment == 'deployed' and not self.main_stop_latched
                and self.clock_progress_ns is not None
                and time.monotonic_ns() - self.clock_progress_ns < 200_000_000
                and self.count_publishers('/bench/main/output') == 1 and self.nav_ready())

    def nav_ready(self):
        now = time.monotonic_ns()
        imu, gnss = (self.sensors.get(key, {}) for key in ('imu', 'gnss'))
        orientation = imu.get('orientation_xyzw')
        geo = gnss.get('value')
        return (isinstance(geo, dict) and all(
                    type(geo.get(key)) in (int, float) and math.isfinite(geo[key]) and abs(geo[key]) <= bound
                    for key, bound in (('latitude_deg', 90), ('longitude_deg', 180), ('altitude_m', math.inf)))
                and orientation is not None and all(map(math.isfinite, orientation))
                and math.hypot(*orientation) > 0
                and 0 <= now - imu.get('received_monotonic_ns', 0) < 750_000_000
                and gnss.get('valid') is True
                and (gnss.get('source') == 'manual_fixture' or
                     0 <= now - gnss.get('received_monotonic_ns', 0) < 750_000_000))

    def capture_state(self, capture_id, state, station_received=False):
        self.camera_status = dict(capture_id=capture_id, state=state, station_received=station_received)

    def command(self, data):
        linear, angular = float(data['linear_mps']), float(data['angular_radps'])
        if not math.isfinite(linear) or not math.isfinite(angular):
            raise ValueError('nonfinite speed')
        msg = Twist()
        msg.linear.x = max(-0.2, min(0.2, linear))
        msg.angular.z = max(-0.5, min(0.5, angular))
        self.motion.publish(msg)
        self.drive_status = dict(linear_mps=msg.linear.x, angular_radps=msg.angular.z,
                                 received_monotonic_ns=time.monotonic_ns())

    def request_capture(self, capture_id, timeout_ms=15000):
        if type(timeout_ms) is not int or not 0 < timeout_ms <= 15000:
            raise ValueError('capture timeout must be within 1–15000 ms')
        if self.modes['camera'] == 'disabled':
            self.send('main', 'error', detail='camera disabled')
            return
        if self.capture_job is not None:
            self.send('main', 'error', detail='camera busy or unavailable')
            return
        if len(self.retained) >= 8:
            self.send('main', 'error', detail='capture buffer full')
            return
        if capture_id is None and self.modes['main'] == 'mock':
            capture_id = self.last_capture_id + 1
        if type(capture_id) is not int or not self.last_capture_id < capture_id <= 2**53 - 1:
            raise ValueError('Main must supply an increasing positive capture ID')
        self.last_capture_id = capture_id
        self.capture_state(capture_id, 'accepted')
        self.send('camera', 'capture_request', capture_id=capture_id)
        self.capture_job = (capture_id, time.monotonic() + timeout_ms / 1000, self.sim_stamp)

    def capture_tick(self):
        if self.capture_job is None:
            return
        capture_id, deadline, _ = self.capture_job
        if time.monotonic() >= deadline:
            if self.pending is not None:
                self.capture.remove_pending_request(self.pending)
            self.pending = None
            self.capture_job = None
            self.capture_state(capture_id, 'failed')
            self.send('main', 'error', capture_id=capture_id, detail='snapshot timeout')
            self.send('camera', 'capture_failed', capture_id=capture_id)
        elif self.pending is None and self.capture.service_is_ready():
            self.pending = self.capture.call_async(Trigger.Request())
            self.pending.add_done_callback(lambda future: self.capture_result(capture_id, future))

    def capture_result(self, capture_id, future):
        if future is not self.pending:
            return
        self.pending = None
        try:
            response = future.result()
            if not response.success:
                return
            metadata = json.loads(response.message)
            stamp = tuple(map(int, metadata['capture_id'].split('_')))
            requested_stamp = self.capture_job[2]
            if requested_stamp is not None and stamp <= requested_stamp:
                return
            self.capture_job = None
            folder = Path(metadata['path'])
            files = {side: str(folder / f'{side}.png') for side in ('left', 'right')}
            if self.fault == 'camera_right_missing' or not all(Path(file).is_file() for file in files.values()):
                self.capture_state(capture_id, 'failed')
                self.send('main', 'error', capture_id=capture_id, detail='incomplete stereo pair')
                self.send('camera', 'capture_failed', capture_id=capture_id)
                return
            self.retained[capture_id] = files
            self.capture_state(capture_id, 'acquired')
            self.send('main', 'capture_complete', capture_id=capture_id, snapshot_id=metadata['capture_id'])
            self.send('camera', 'capture_input', capture_id=capture_id,
                      snapshot_id=metadata['capture_id'], images=files,
                      stamp_ns=stamp[0] * 10**9 + stamp[1], free_slots=8-len(self.retained))
            if self.modes['camera'] == 'mock':
                self.held.add(capture_id)
                self.capture_state(capture_id, 'held')
                self.send('main', 'image_retained', capture_id=capture_id)
                self.transfer(capture_id)
        except (ValueError, OSError, RuntimeError) as error:
            self.capture_state(capture_id, 'failed')
            self.send('camera', 'capture_failed', capture_id=capture_id)
            self.send('main', 'error', capture_id=capture_id, detail=str(error))

    def transfer(self, capture_id):
        if self.fault == 'wifi_down':
            self.send('main', 'error', capture_id=capture_id, detail='simulated Wi-Fi disconnect')
        elif self.modes['station'] != 'disabled':
            self.send('station', 'image_transfer', capture_id=capture_id,
                      images=self.retained[capture_id])
            if self.modes['station'] == 'mock' and all(Path(path).is_file() for path in self.retained[capture_id].values()):
                self.capture_state(capture_id, 'transferred', True)
                self.send('camera', 'image_received', capture_id=capture_id)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preset', choices=PRESETS, default='all')
    parser.add_argument('--set', action='append', default=[], metavar='ROLE=MODE')
    parser.add_argument('--fault', choices=('none', 'motor_stop', 'wifi_down', 'camera_right_missing', 'deployment_failure', 'drop_drive_ack',
                                           'delay_drive_ack', 'duplicate_cmd', 'stale_cmd'), default='none')
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--manual-sensors', type=Path)
    parser.add_argument('--track-separation', type=float)
    parser.add_argument('--odom-radius', type=float)
    parser.add_argument('--allow-external-deploy', action='store_true')
    parser.add_argument('--goal', help='latitude_deg,longitude_deg,altitude_m (WGS84)')
    args = parser.parse_args()
    goal = None
    if args.goal:
        try:
            goal = list(map(float, args.goal.split(',')))
            if len(goal) != 3 or not all(map(math.isfinite, goal)) or abs(goal[0]) > 90 or abs(goal[1]) > 180:
                raise ValueError
        except ValueError:
            parser.error('goal must be finite WGS84 latitude,longitude,altitude')
    for value in (args.track_separation, args.odom_radius):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error('track separation and odometry radius must be positive')
    modes = dict(zip(ROLES, PRESETS[args.preset]))
    for option in args.set:
        role, _, mode = option.partition('=')
        if role not in modes or mode not in ('mock', 'external', 'disabled'):
            parser.error('expected ROLE=mock|external|disabled')
        modes[role] = mode
    manual = {}
    if args.manual_sensors:
        data = json.loads(args.manual_sensors.read_text())
        for name, spec in data.items():
            if name not in ('gnss', 'magnetic_field', 'pressure', 'temperature', 'battery_voltage', 'mechanism'):
                parser.error(f'unsupported manual sensor {name}')
            if not isinstance(spec, dict) or not {'value', 'unit', 'frame', 'valid'} <= spec.keys() or type(spec['valid']) is not bool:
                parser.error(f'{name} requires value, unit, frame and boolean valid')
            manual[name] = {**spec, 'source': 'manual_fixture', 'stamp_ns': None}
        json.dumps(manual, allow_nan=False)
    rclpy.init()
    with args.log.open('x', buffering=1) as log:
        node = Bench(modes, log, args.fault, manual, args.track_separation, goal, args.allow_external_deploy, args.odom_radius)
        node.send('station', 'configuration', modes=modes, fault=args.fault)
        try:
            rclpy.spin(node)
        except (KeyboardInterrupt, ExternalShutdownException):
            pass
        finally:
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == '__main__':
    main()
