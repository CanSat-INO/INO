"""Bridge bench v1 JSON to a persistent native worker on the same Linux host."""
import argparse
from collections import Counter, deque
import json
import math
import os
from pathlib import Path
import secrets
import struct
import subprocess
import time

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock as ClockMessage
from std_msgs.msg import String


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError('expected finite number')
    return str(value)


def integer(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError('expected nonnegative 63-bit integer')
    return str(value)


def drive_settings(data):
    settings = data.get('drive_settings') or {}
    return [number(settings.get(key) or 0) for key in
            ('track_width_m', 'max_linear_mps', 'max_angular_radps', 'simulated_odometry_radius_m')]


def encoder_fields(data):
    encoder = data.get('encoder') or {}
    return [integer(encoder['stamp_ns']) if 'stamp_ns' in encoder else '-1',
            number(encoder.get('forward_mps', 0)), integer(encoder.get('received_monotonic_ns', 0))]


def track_fields(data):
    tracks = data.get('track_odometry') or {}
    fields = []
    for side in ('left', 'right'):
        track = tracks.get(side)
        if not track or track['source'] != 'gazebo_track_controller':
            fields.append('0')
            continue
        fields.extend(['1', integer(track['stamp_ns']), integer(track['received_monotonic_ns']),
                       number(track['belt_mps']), number(track['integrated_belt_m'])])
    return fields


def camera_fields(camera):
    return [integer(camera['capture_id']), camera['state'], integer(camera['free_slots']),
            str(int(camera['ready'] is True)), str(int(camera['station_received'] is True))]


def image_fields(filename):
    path = Path(filename)
    with path.open('rb') as stream:
        header = stream.read(24)
    if header[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR' or len(header) != 24:
        raise ValueError('expected PNG image')
    width, height = struct.unpack('>II', header[16:])
    if not width or not height:
        raise ValueError('invalid PNG dimensions')
    return [os.fsencode(path).hex(), integer(width), integer(height), integer(path.stat().st_size)]


class Bridge:
    def __init__(self, node, args):
        self.node = node
        self.role = args.role
        self.mode = args.mode
        self.controller_boot = secrets.randbits(63) or 1
        self.topic = f'/bench/{self.role}/input'
        self.output = node.create_publisher(String, f'/bench/{self.role}/output', 20)
        self.receiver = secrets.randbits(63) or 1
        self.accept_after = time.monotonic_ns()
        self.latest = None
        self.settings = None
        self.events = deque(maxlen=8)
        self.stamp = None
        self.progress = None
        self.report_after = 0
        self.reset = False
        self.hold = False
        self.new_bench = False
        self.pending = None
        self.diagnostics = args.diagnostics.open('w', buffering=1) if getattr(args, 'diagnostics', None) else None
        self.invalidations = Counter()
        self.publisher = None
        self.boot = None
        self.retired_boots = set()
        self.process = subprocess.Popen(
            [str(args.binary.resolve(strict=True)), args.role, args.mode],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0, start_new_session=True)
        if self.diagnostics is not None:
            self.record('startup', middleware=rclpy.get_rmw_implementation_identifier(),
                        worker_pid=self.process.pid)
        os.set_blocking(self.process.stdout.fileno(), False)
        node.create_subscription(String, self.topic, self.receive, 20)
        node.create_subscription(ClockMessage, '/clock', self.clock, qos_profile_sensor_data)
        node.create_timer(0.05, self.tick, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def record(self, event, **fields):
        if self.diagnostics is not None:
            self.diagnostics.write(json.dumps(dict(event=event, wall_ns=time.monotonic_ns(), **fields)) + '\n')

    def clock(self, message, info):
        stamp = message.clock.sec * 10**9 + message.clock.nanosec
        self.record("clock", sim_ns=stamp, source_ns=info.get("source_timestamp"),
                    middleware_receive_ns=info.get("received_timestamp"))
        if self.stamp is not None and stamp < self.stamp:
            self.invalidate(reason="clock_reversed")
        if self.stamp != stamp:
            self.progress = time.monotonic_ns()
        self.stamp = stamp

    def invalidate(self, preserve_controller=False, reason='invalid_input_or_session'):
        if self.diagnostics is not None:
            self.invalidations[reason] += 1
            self.record('invalidated', reason=reason, count=self.invalidations[reason])
        self.accept_after = time.monotonic_ns()
        self.latest = None
        self.settings = None
        self.events.clear()
        if preserve_controller and self.mode == 'hybrid':
            self.hold = True
        else:
            self.reset = True
            self.hold = False

    def publisher_id(self, info):
        source = info.get('publisher_gid')
        if source is not None:
            return bytes(source['data'] if isinstance(source, dict) else source)
        # Jazzy omits publisher_gid from MessageInfo. Keep the single-publisher
        # requirement and use the graph endpoint identity for epoch changes.
        endpoints = self.node.get_publishers_info_by_topic(self.topic)
        if len(endpoints) == 1 and any(endpoints[0].endpoint_gid):
            return bytes(endpoints[0].endpoint_gid)
        return None

    def receive(self, message: String, info):
        now = time.monotonic_ns()
        self.record('bench_receive')
        publishers = self.node.count_publishers(self.topic)
        if publishers != 1 or not self.clock_running(now):
            reason = 'publisher_count' if publishers != 1 else 'clock_stale'
            self.invalidate(preserve_controller=True, reason=reason)
            return
        publisher = self.publisher_id(info)
        if publisher is None:
            self.invalidate(reason='publisher_identity_unavailable')
            return
        if self.publisher is not None and publisher != self.publisher:
            self.invalidate(reason='publisher_identity_changed')
        self.publisher = publisher
        try:
            data = json.loads(message.data)
            if data['version'] != 1 or data['role'] != self.role:
                raise ValueError('incompatible bench message')
            boot = data['bench_boot_id']
            started = data['bench_started_ns']
            sent = data['bench_sent_ns']
            if any(type(value) is not int for value in (boot, started, sent)):
                raise ValueError('invalid bench epoch fields')
            if not boot or boot in self.retired_boots or not 0 <= started <= sent <= now:
                return
            if sent < self.accept_after:
                self.record('bench_rejected', reason='before_valid_epoch', sent_ns=sent)
                return
            self.record('bench_accepted', sent_ns=sent, age_ns=now - sent)
            if self.boot is not None and boot != self.boot:
                self.retired_boots.add(self.boot)
                self.invalidate()
                self.new_bench = True
            self.boot = boot
            kind = data['kind']
            if self.role == 'drive' and kind == 'drive_settings':
                self.settings = 'settings ' + ' '.join([
                    *encoder_fields(data), *drive_settings(data), *track_fields(data)])
            elif self.role == 'drive' and kind == 'stop':
                self.invalidate()
            elif self.role == 'drive' and kind == 'drive_request':
                if data['boot_id'] != boot or data['started_ns'] != started:
                    raise ValueError('Drive request does not match bench epoch')
                if type(data['issued_ns']) is not int or data['issued_ns'] < self.accept_after:
                    return
                self.latest = ('drive ' + ' '.join([
                    integer(boot), integer(self.receiver), integer(data['started_ns']),
                    integer(data['issued_ns']), integer(data['request_id']),
                    number(data['linear_mps']), number(data['angular_radps']),
                    *encoder_fields(data), *drive_settings(data), *track_fields(data)]))
            elif self.role == 'main' and kind == 'sensors':
                imu = data['sensors'].get('imu') or {}
                if imu and imu['source'] not in ('gazebo', 'numerical'):
                    raise ValueError('unsupported IMU source')
                values = imu['acceleration_mps2'] + imu['angular_radps'] if imu else [0] * 6
                if len(values) != 6:
                    raise ValueError('invalid IMU axes')
                orientation = imu.get('orientation_xyzw')
                gnss = data['sensors'].get('gnss') or {}
                mechanism = data['sensors'].get('mechanism') or {}
                fixture = mechanism.get('value', {}) if mechanism.get('source') == 'manual_fixture' and mechanism.get('valid') is True else {}
                if not isinstance(fixture, dict):
                    raise ValueError('mechanism fixture must be an object')
                goal = data.get('goal_wgs84') or fixture.get('goal_wgs84')
                goal_geo = [number(value) for value in goal] if isinstance(goal, list) and len(goal) == 3 else []
                gnss_source = {'manual_fixture': '1', 'gazebo_navsat': '2', 'numerical': '3'}.get(gnss.get('source'), '0')
                if gnss_source != '0' and gnss.get('valid') is True:
                    geo = [number(gnss['value'][key]) for key in ('latitude_deg', 'longitude_deg', 'altitude_m')]
                else:
                    geo = []
                quat = ([number(value) for value in orientation]
                        if isinstance(orientation, list) and len(orientation) == 4 else [])
                pressure = data['sensors'].get('pressure') or {}
                has_pressure = (pressure.get('source') == 'numerical' and pressure.get('valid') is True)
                extra = ['hybrid', '1' if imu.get('source') == 'numerical' else '0',
                         '1' if has_pressure else '0']
                if has_pressure:
                    extra += [integer(pressure['stamp_ns']), integer(pressure['received_monotonic_ns']),
                              number(pressure['value'])]
                if self.mode == 'hybrid':
                    extra.append(integer(data['control_sim_ns']))
                self.latest = 'sensors ' + ' '.join([
                    integer(imu['stamp_ns']) if imu else '-1', integer(imu.get('received_monotonic_ns', 0)),
                    '1' if data.get('deployment') == 'deployed' else '0',
                    *(number(value) for value in values),
                    '1' if quat else '0', *quat, '1' if geo else '0', *geo,
                    '1' if fixture.get('release_confirmed') is True else '0',
                    '1' if fixture.get('landing_confirmed') is True else '0',
                    '1' if goal_geo else '0', *goal_geo,
                    integer(self.receiver), integer(data['bench_boot_id']),
                    integer(data['bench_started_ns']), integer(data['last_capture_id']),
                    gnss_source,
                    integer(gnss['stamp_ns']) if gnss.get('stamp_ns') is not None else '-1',
                    integer(gnss.get('received_monotonic_ns', 0)),
                    *self.status_fields(data), *extra])
            elif self.role == 'camera' and kind == 'camera_status':
                self.settings = 'camera_status ' + ' '.join(camera_fields(data['camera_status']))
            elif self.role == 'camera' and kind == 'capture_input':
                self.events.append('capture ' + ' '.join([
                    integer(data['capture_id']), integer(data['stamp_ns']), integer(data['free_slots']),
                    *image_fields(data['images']['left']), *image_fields(data['images']['right'])]))
            elif self.role == 'camera' and kind in ('capture_request', 'capture_failed', 'image_received'):
                self.events.append(f"{kind} {integer(data['capture_id'])}")
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as error:
            self.invalidate()
            self.node.get_logger().warning(f'bench input rejected: {error}')

    @staticmethod
    def status_fields(data):
        drive = data.get('drive_status')
        camera = data.get('camera_status')
        fields = ['1' if drive else '0']
        if drive:
            fields.extend([integer(drive['received_monotonic_ns']), number(drive['linear_mps']),
                           number(drive['angular_radps'])])
        fields.append('1' if camera else '0')
        if camera:
            fields.extend(camera_fields(camera))
        return fields

    def clock_running(self, now):
        return self.progress is not None and now - self.progress < 200_000_000

    def tick(self):
        now = time.monotonic_ns()
        publishers = self.node.count_publishers(self.topic)
        clock_running = self.clock_running(now)
        if publishers != 1 or not clock_running:
            if self.mode == 'hybrid' and now >= self.report_after:
                age = 'unavailable' if self.progress is None else f'{(now - self.progress) / 1e6:.0f} ms'
                self.node.get_logger().warning(
                    f'Main input held: {publishers} publisher(s) on {self.topic}, clock update age {age}'
                )
                self.report_after = now + 5_000_000_000
            reason = "publisher_count" if publishers != 1 else "clock_stale"
            self.invalidate(preserve_controller=True, reason=reason)
        if self.pending is not None:
            sent, event = self.pending
            try:
                line = os.read(self.process.stdout.fileno(), 256)
            except BlockingIOError:
                if now - sent >= 250_000_000:
                    raise RuntimeError('native worker missed the IPC deadline')
                return
            if not line or line.count(b'\n') != 1 or not line.endswith(b'\n'):
                raise RuntimeError('native worker returned an incomplete response')
            self.pending = None
            self.record('worker_reply', request=event.partition(' ')[0], round_trip_ns=now - sent)
            if not self.reset and not self.hold and sent >= self.accept_after and now - sent < 250_000_000:
                self.publish_reply(line, event)
        if self.reset:
            event = 'new_bench' if self.new_bench else 'reset'
            self.reset = False
            self.new_bench = False
        elif self.hold:
            event = 'hold'
            self.hold = False
        elif self.events:
            event = self.events.popleft()
        else:
            event = self.latest or self.settings or 'idle'
            if self.latest is None:
                self.settings = None
            self.latest = None
        if len(event) > 3500:
            raise ValueError('native worker input exceeds the IPC limit')
        self.process.stdin.write(f'{now} {event}\n'.encode('ascii'))
        self.pending = (now, event)

    def publish_reply(self, line, event):
        fields = line.decode('ascii').split()
        if event in ('reset', 'new_bench'):
            return
        mission_status = None
        if self.mode == 'hybrid' and '|' in fields:
            split = fields.index('|')
            tail, fields = fields[split + 1:], fields[:split]
            if len(tail) != 4 or tail[0] != 'state' or tail[2] != 'generation':
                raise RuntimeError('invalid hybrid worker state')
            mission_status = {'state': int(tail[1]), 'bench_boot_id': self.boot,
                              'controller_pid': self.process.pid, 'controller_boot': self.controller_boot,
                              'controller_generation': int(tail[3])}
        if not fields:
            if mission_status is None:
                return
            fields = ['status']
        kind, *values = fields
        if kind in ('capture', 'image_retained'):
            payload = {'capture_id': int(values[0])}
            if kind == 'capture' and len(values) > 1:
                payload['timeout_ms'] = int(values[1])
        elif kind == 'motor':
            payload = {'linear_mps': float(values[-2]), 'angular_radps': float(values[-1])}
            payload['request_id'] = int(values[0])
            request = event.split()
            if request[0] != 'drive' or payload['request_id'] != int(request[5]):
                return
            payload.update(bench_boot_id=int(request[1]), request_issued_ns=int(request[4]))
        elif kind in ('drive', 'stop', 'deploy'):
            keys = ('protocol', 'mission', 'sender_boot', 'receiver_boot', 'sequence',
                    'issued_ns', 'valid_for_ms')
            payload = dict(zip(keys, map(int, values[:len(keys)]), strict=True))
            if kind == 'drive':
                payload.update(linear_mps=float(values[7]), angular_radps=float(values[8]))
            elif kind == 'stop':
                payload['reason'] = values[7]
            else:
                payload.update(release_confirmed=True, landing_confirmed=True, request_id=int(values[7]))
                if self.mode == 'hybrid':
                    payload['timeout_ms'] = int(values[8])
        elif kind == 'status':
            payload = {'detail': ' '.join(values)}
        else:
            raise RuntimeError('native worker returned an unknown action')
        if mission_status:
            self.record('main_output', state=mission_status['state'], action=kind)
        self.output.publish(String(data=json.dumps({'kind': kind, **payload,
            **({'mission_status': mission_status} if mission_status else {})}, allow_nan=False)))

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdin.close()
        self.process.stdout.close()
        if self.diagnostics is not None:
            self.diagnostics.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=('main', 'drive', 'camera'))
    parser.add_argument('binary', type=Path)
    parser.add_argument('mode', choices=('template', 'example', 'combined-example', 'hybrid'))
    parser.add_argument('--diagnostics', type=Path)
    args = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node(f'ino_sdk_{args.role}')
    bridge = None
    try:
        bridge = Bridge(node, args)
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if bridge is not None:
            bridge.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
