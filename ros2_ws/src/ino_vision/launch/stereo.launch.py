"""Use the camera rig's rectifier and standard ROS disparity/cloud components."""

from pathlib import Path
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def stereo_nodes(context):
    def option(name):
        return LaunchConfiguration(name).perform(context)

    if option('source') not in ('rectified', 'raw'):
        raise ValueError('source must be rectified or raw')
    algorithm = {'bm': 0, 'sgbm': 1}.get(option('algorithm'))
    if algorithm is None:
        raise ValueError('algorithm must be bm or sgbm')

    output = '/' + option('output_namespace').strip('/')
    if output == '/' or output == '/stereo':
        raise ValueError('Choose a separate output namespace, e.g. /vision')
    source = option('input_namespace').rstrip('/')
    actions = []
    if option('source') == 'raw':
        calibration = Path(option('calibration')).expanduser()
        if not calibration.is_file():
            raise ValueError('raw input needs calibration:=PATH to the matching effective.yaml')
        source = output + '/rectified'
        camera = Path(get_package_share_directory('ino_camera_sim'))
        remaps = []
        for side in ('left', 'right'):
            for name in ('image', 'camera_info'):
                remaps.extend(('-r', f'/stereo/{side}/{name}:={source}/{side}/{name}'))
        actions.append(ExecuteProcess(
            cmd=[sys.executable, str(camera / 'tools/rectify.py'), '--config', str(calibration),
                 '--ros-args', '-p', 'use_sim_time:=true', *remaps],
            output='screen',
        ))

    camera_infos = [(f'{side}/camera_info', f'{source}/{side}/camera_info')
                    for side in ('left', 'right')]
    disparity_images = [(f'{side}/image_rect', f'{source}/{side}/image')
                        for side in ('left', 'right')]
    clock = {'use_sim_time': True, 'approximate_sync': False}
    actions.extend([
        Node(package='stereo_image_proc', executable='disparity_node', namespace=output,
             parameters=[clock, {'stereo_algorithm': algorithm}], output='screen',
             remappings=[*camera_infos, *disparity_images]),
        Node(package='stereo_image_proc', executable='point_cloud_node', namespace=output,
             parameters=[clock], output='screen',
             remappings=[*camera_infos, ('left/image_rect_color', f'{source}/left/image')]),
    ])
    if option('rviz').lower() == 'true':
        if Path('/mnt/wslg').is_dir():
            actions.append(SetEnvironmentVariable('QT_QPA_PLATFORM', 'xcb'))
        rviz = Path(get_package_share_directory('ino_vision')) / 'config/stereo.rviz'
        actions.append(Node(package='rviz2', executable='rviz2', arguments=['-d', str(rviz)],
                            parameters=[{'use_sim_time': True}],
                            remappings=[('/vision/points2', f'{output}/points2')], output='screen'))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('source', default_value='rectified'),
        DeclareLaunchArgument('calibration', default_value=''),
        DeclareLaunchArgument('input_namespace', default_value='/stereo'),
        DeclareLaunchArgument('output_namespace', default_value='/vision'),
        DeclareLaunchArgument('algorithm', default_value='bm'),
        DeclareLaunchArgument('rviz', default_value='false'),
        OpaqueFunction(function=stereo_nodes),
    ])
