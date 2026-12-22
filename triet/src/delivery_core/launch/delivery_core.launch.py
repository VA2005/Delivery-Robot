from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # Declare CLI launch arguments
    server_base_url_arg = DeclareLaunchArgument(
        'server_base_url',
        default_value='https://cold-spooky-coffin-g459qjp65pgrfw7v4.app.github.dev',
        description='Base HTTP/HTTPS URL of the Module 1 FastAPI server'
    )

    fastapi_ws_url_arg = DeclareLaunchArgument(
        'fastapi_ws_url',
        default_value='wss://cold-spooky-coffin-g459qjp65pgrfw7v4-8000.app.github.dev/ws/robot',
        description='WebSocket URL for the Module 1 FastAPI server'
    )

    robot_key_arg = DeclareLaunchArgument(
        'robot_key',
        default_value='dev-robot-key',
        description='Shared ROBOT_KEY for authentication'
    )

    rotation_interval_arg = DeclareLaunchArgument(
        'rotation_interval',
        default_value='50.0',
        description='QR token rotation interval in seconds'
    )

    buzzer_pin_1_arg = DeclareLaunchArgument(
        'buzzer_pin_1',
        default_value='-1',
        description='GPIO (BCM) of the compartment 1 buzzer, -1 = no buzzer'
    )

    buzzer_pin_2_arg = DeclareLaunchArgument(
        'buzzer_pin_2',
        default_value='-1',
        description='GPIO (BCM) of the compartment 2 buzzer, -1 = no buzzer'
    )

    # 1. Central Finite State Machine (Dual-Compartment Mode)
    mission_manager_node = Node(
        package='delivery_core',
        executable='mission_manager_node',
        name='mission_manager_node',
        output='screen'
    )

    # 2. Dynamic QR Code Display Node
    qr_display_node = Node(
        package='delivery_core',
        executable='qr_display_node',
        name='qr_display_node',
        output='screen',
        parameters=[{
            'server_base_url': LaunchConfiguration('server_base_url'),
            'robot_key': LaunchConfiguration('robot_key'),
            'rotation_interval': LaunchConfiguration('rotation_interval'),
        }]
    )

    # 3. FastAPI WebSocket Bridge Node
    web_bridge_node = Node(
        package='delivery_core',
        executable='web_bridge_node',
        name='web_bridge_node',
        output='screen',
        parameters=[{
            'fastapi_ws_url': LaunchConfiguration('fastapi_ws_url'),
            'robot_key': LaunchConfiguration('robot_key'),
        }]
    )

    # 4. Compartment Servo Node (Raspberry Pi only, needs pigpiod)
    servo_node = Node(
        package='delivery_core',
        executable='servo_node',
        name='servo_node',
        output='screen',
        parameters=[{
            'buzzer_pin_1': LaunchConfiguration('buzzer_pin_1'),
            'buzzer_pin_2': LaunchConfiguration('buzzer_pin_2'),
        }]
    )

    return LaunchDescription([
        server_base_url_arg,
        fastapi_ws_url_arg,
        robot_key_arg,
        rotation_interval_arg,
        buzzer_pin_1_arg,
        buzzer_pin_2_arg,
        mission_manager_node,
        qr_display_node,
        web_bridge_node,
        servo_node,
    ])