"""Launch the bridge with the device token inherited from the environment."""

from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

from launch import LaunchDescription


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("robot_id", default_value="", description="Numeric Fleet Monitor robot ID"),
        DeclareLaunchArgument("robot_name", default_value="", description="Human-readable robot name (auto-detected if empty)"),
        DeclareLaunchArgument("heartbeat_interval", default_value="30", description="Heartbeat interval in seconds"),
        DeclareLaunchArgument("topic_battery", default_value="/battery_state"),
        DeclareLaunchArgument("topic_diagnostics", default_value="/diagnostics"),
        DeclareLaunchArgument("topic_cmd_vel", default_value="/cmd_vel"),
        DeclareLaunchArgument("topic_odom", default_value="/odom"),
        DeclareLaunchArgument("topic_robot_description", default_value="/robot_description"),

        Node(
            package="vnrobo_fleet_bridge",
            executable="fleet_bridge",
            name="vnrobo_fleet_bridge",
            output="screen",
            parameters=[{
                "robot_id": ParameterValue(LaunchConfiguration("robot_id"), value_type=str),
                "robot_name": ParameterValue(LaunchConfiguration("robot_name"), value_type=str),
                "heartbeat_interval": ParameterValue(LaunchConfiguration("heartbeat_interval"), value_type=int),
                "topic_battery": LaunchConfiguration("topic_battery"),
                "topic_diagnostics": LaunchConfiguration("topic_diagnostics"),
                "topic_cmd_vel": LaunchConfiguration("topic_cmd_vel"),
                "topic_odom": LaunchConfiguration("topic_odom"),
                "topic_robot_description": LaunchConfiguration("topic_robot_description"),
            }],
        ),
    ])
