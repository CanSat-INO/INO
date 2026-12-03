"""Publish saved reconstructed stereo points for RViz without Gazebo."""
import argparse
from pathlib import Path

import numpy as np


def load_cloud(path, frame_override=None):
    with np.load(path, allow_pickle=False) as data:
        points = np.asarray(data['xyz'], dtype=np.float32)
        frame = frame_override or (str(data['frame_id'].item()) if 'frame_id' in data else None)
    if not frame or not frame.strip():
        raise ValueError('点群の座標系が記録されていません。--frame で確認済みの座標系を指定してください。')
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError('点群の配列は有限値の Nx3 である必要があります。')
    return points, frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cloud', type=Path)
    parser.add_argument('--frame')
    args = parser.parse_args()
    points, frame = load_cloud(args.cloud, args.frame)
    import rclpy
    from rclpy.node import Node
    from rclpy.executors import ExternalShutdownException
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from sensor_msgs.msg import PointCloud2
    from sensor_msgs_py import point_cloud2
    from std_msgs.msg import Header
    rclpy.init()
    node = Node('saved_stereo_cloud')
    publisher = node.create_publisher(PointCloud2, '/cloud_map',
                                      QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    header = Header(frame_id=frame)
    message = point_cloud2.create_cloud_xyz32(header, points)
    try:
        while rclpy.ok():
            message.header.stamp = node.get_clock().now().to_msg()
            publisher.publish(message)
            rclpy.spin_once(node, timeout_sec=1.)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
