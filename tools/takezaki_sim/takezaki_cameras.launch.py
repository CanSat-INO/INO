"""Display the Takezaki Gazebo stereo pair in RViz2."""
from pathlib import Path
import sys

from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node


def generate_launch_description():
    directory = Path(__file__).resolve().parent
    return LaunchDescription([
        ExecuteProcess(cmd=[sys.executable,str(directory/'takezaki_camera_relay.py')],output='screen'),
        Node(package='rviz2', executable='rviz2',
             arguments=['-d', str(directory / 'takezaki_cameras.rviz')],
             additional_env={'QT_QPA_PLATFORM': 'xcb'},
             output='screen'),
    ])
