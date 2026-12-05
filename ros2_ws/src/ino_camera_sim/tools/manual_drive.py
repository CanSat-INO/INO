"""Fail-closed Lab jog control for the isolated stereo simulation."""
import argparse
import json
from pathlib import Path
import time


LEASE_NS = 250_000_000
DIRECTIONS = {"forward": (.04, 0.), "reverse": (-.04, 0.),
              "left": (0., .18), "right": (0., -.18)}


def command(path, now_ns):
    try:
        with path.open(encoding="utf-8") as stream:
            request = json.loads(stream.read(512))
        issued = request["at_ns"]
        if type(issued) is int and 0 <= now_ns - issued < LEASE_NS:
            return DIRECTIONS.get(request["direction"], (0., 0.))
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return 0., 0.


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lease", type=Path)
    parser.add_argument("topic")
    args = parser.parse_args()

    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.clock import Clock, ClockType

    rclpy.init()
    node = rclpy.create_node("lab_camera_manual_drive")
    publisher = node.create_publisher(Twist, args.topic, 1)

    def tick():
        twist = Twist()
        twist.linear.x, twist.angular.z = command(args.lease, time.monotonic_ns())
        publisher.publish(twist)

    node.create_timer(.05, tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            publisher.publish(Twist())
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
