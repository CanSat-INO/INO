"""Relay Gazebo camera messages into local ROS 2 image topics."""
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image

from gz.msgs.camera_info_pb2 import CameraInfo as GzCameraInfo
from gz.msgs.image_pb2 import Image as GzImage
from gz.transport import Node


def header(target, source):
    target.stamp.sec = source.stamp.sec
    target.stamp.nanosec = source.stamp.nsec
    target.frame_id = next((item.value[0] for item in source.data
                            if item.key == 'frame_id' and item.value), '')


def image_message(source):
    output = Image()
    output.height, output.width, output.step = source.height, source.width, source.step
    pixel_format = source.DESCRIPTOR.fields_by_name['pixel_format_type'].enum_type
    label = pixel_format.values_by_number[source.pixel_format_type].name
    output.encoding = {'RGB_INT8':'rgb8', 'BGR_INT8':'bgr8', 'L_INT8':'mono8'}[label]
    output.data = source.data
    header(output.header,source.header)
    return output


def camera_info_message(source):
    output = CameraInfo()
    output.width, output.height = source.width, source.height
    output.distortion_model = 'plumb_bob'
    output.d = list(source.distortion.k)
    output.k = list(source.intrinsics.k)
    output.p = list(source.projection.p)
    output.r = list(source.rectification_matrix)
    header(output.header,source.header)
    return output


def register(transport, node, topic, wire_type, ros_type, convert):
    publisher = node.create_publisher(ros_type,topic,qos_profile_sensor_data)
    def receive(message):
        try:
            publisher.publish(convert(message))
        except (KeyError,ValueError,AssertionError) as error:
            node.get_logger().error(f'{topic}: {error}', throttle_duration_sec=5)
    transport.subscribe(wire_type,topic,receive)


def main():
    rclpy.init()
    node = rclpy.create_node('takezaki_camera_relay')
    transport = Node()
    topics = []
    try:
        for side in ('left','right'):
            for suffix, wire_type, ros_type, convert in [
                ('image',GzImage,Image,image_message),
                ('camera_info',GzCameraInfo,CameraInfo,camera_info_message),
            ]:
                topic=f'/raw/{side}/{suffix}'
                register(transport,node,topic,wire_type,ros_type,convert)
                topics.append(topic)
        rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException):
        pass
    finally:
        for topic in topics:
            transport.unsubscribe(topic)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__=='__main__':
    main()
