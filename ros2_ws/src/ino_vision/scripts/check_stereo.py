#!/usr/bin/env python3
"""Check a finite cloud and the corresponding disparity at acquisition time."""

import argparse
import json
import math
import time

import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py.point_cloud2 import read_points_numpy
from stereo_msgs.msg import DisparityImage


def sample_key(msg):
    header = msg.header
    return (header.stamp.sec, header.stamp.nanosec, header.frame_id)


def finite_cloud(namespace, key, disparity, cloud):
    if not key[2] or not all(math.isfinite(v) and v > 0 for v in (disparity.t, disparity.f)):
        return None
    xyz = read_points_numpy(cloud, field_names=('x', 'y', 'z'))
    valid = np.isfinite(xyz).all(axis=1) & (xyz[:, 2] > 0)
    if not valid.any():
        return None
    return {'namespace': namespace, 'stamp': key[:2], 'frame': key[2],
            'focal_length_px': disparity.f, 'baseline_m': disparity.t,
            'points': int(valid.sum()), 'pixels': int(len(xyz)),
            'median_depth_m': float(np.median(xyz[valid, 2]))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--namespace', action='append', help='repeat to compare the same frame')
    parser.add_argument('--timeout', type=float, default=20.0)
    args, ros_args = parser.parse_known_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error('--timeout must be finite and positive')
    namespaces = {'/' + value.strip('/'): ({}, {}) for value in args.namespace or ['/vision']}
    if '/' in namespaces:
        parser.error('--namespace must identify a stereo pipeline')
    rclpy.init(args=ros_args)
    node = rclpy.create_node('ino_vision_check')

    def keep(recent, msg):
        recent[sample_key(msg)] = msg
        while len(recent) > 12:
            del recent[next(iter(recent))]

    for name, (disparity, clouds) in namespaces.items():
        node.create_subscription(DisparityImage, name + '/disparity', lambda msg, store=disparity: keep(store, msg),
                                 qos_profile_sensor_data)
        node.create_subscription(PointCloud2, name + '/points2', lambda msg, store=clouds: keep(store, msg),
                                 qos_profile_sensor_data)
    deadline = time.monotonic() + args.timeout
    seen = set()
    try:
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
            available = [d.keys() & c.keys() for d, c in namespaces.values()]
            for key in sorted(set.intersection(*available) - seen):
                seen.add(key)
                reports = [finite_cloud(name, key, d[key], c[key])
                           for name, (d, c) in namespaces.items()]
                if all(report is not None for report in reports):
                    for report in reports:
                        print(json.dumps(report))
                    return 0
        counts = {name: {'disparity': len(d), 'clouds': len(c)} for name, (d, c) in namespaces.items()}
        print(f'No matching disparity and finite point cloud: {counts}')
        return 1
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
