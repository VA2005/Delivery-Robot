import asyncio
import threading
import json
import ssl
import websockets
import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Int32


class WebBridgeNode(Node):
    def __init__(self):
        super().__init__('web_bridge_node')

        self.declare_parameter('fastapi_ws_url', 'ws://localhost:8000/ws/robot')
        self.declare_parameter('robot_key', 'dev-robot-key')

        base_ws = self.get_parameter('fastapi_ws_url').value
        robot_key = self.get_parameter('robot_key').value

        if '?key=' not in base_ws:
            self.ws_url = f"{base_ws}?key={robot_key}"
        else:
            self.ws_url = base_ws

        self.event_pub = self.create_publisher(String, '/mission_event', 10)
        self.compartment_pub = self.create_publisher(Int32, '/unlock_compartment', 10)

        self.ws_thread = threading.Thread(target=self.start_async_loop, daemon=True)
        self.ws_thread.start()
        self.get_logger().info(f'Web Bridge connecting to: {self.ws_url}')

    def start_async_loop(self):
        asyncio.run(self.websocket_listener())

    async def websocket_listener(self):
        ssl_context = None
        if self.ws_url.startswith('wss://'):
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE

        while rclpy.ok():
            try:
                async with websockets.connect(self.ws_url, ssl=ssl_context) as websocket:
                    self.get_logger().info('Connected to Module 1 FastAPI WebSocket!')
                    async for message in websocket:
                        self.handle_server_message(message)
            except Exception as e:
                self.get_logger().warn(f'WebSocket disconnected ({e}). Retrying in 3s...')
                await asyncio.sleep(3.0)

    def handle_server_message(self, raw_msg: str):
        self.get_logger().info(f'Raw message from server: {raw_msg}')
        try:
            data = json.loads(raw_msg)
        except json.JSONDecodeError:
            return

        msg_type = (data.get('cmd') or data.get('event') or data.get('command') or '').upper()
        compartment = data.get('compartment')
        order_id = data.get('order_id')

        # 1. Order created -> Pass exact compartment number (e.g., ORDER_CREATED:1)
        if msg_type in ['ORDER_CREATED', 'START_ORDER']:
            comp_id = compartment if compartment in [1, 2] else 1
            ros_msg = String()
            ros_msg.data = f'ORDER_CREATED:{comp_id}'
            self.event_pub.publish(ros_msg)
            self.get_logger().info(
                f'Order #{order_id} created -> Reserved Compartment {comp_id}'
            )

        # 2. Compartment unlocked -> Publish specific compartment ID (1 or 2)
        elif msg_type in ['UNLOCK', 'UNLOCK_COMMAND']:
            if compartment is not None:
                comp_msg = Int32()
                comp_msg.data = int(compartment)
                self.compartment_pub.publish(comp_msg)
                self.get_logger().info(
                    f'UNLOCK Order #{order_id} -> Sent unlock for Compartment {compartment}'
                )
            else:
                ros_msg = String()
                ros_msg.data = 'UNLOCK_COMMAND'
                self.event_pub.publish(ros_msg)

        # 3. Optional: If server broadcasts when staff clicks "Mark loaded"
        elif msg_type in ['ORDER_LOADED', 'LOADED', 'LOAD_COMPLETE']:
            ros_msg = String()
            if compartment in [1, 2]:
                ros_msg.data = f'LOAD_COMPLETE:{compartment}'
            else:
                ros_msg.data = 'LOAD_COMPLETE'
            self.event_pub.publish(ros_msg)


def main(args=None):
    rclpy.init(args=args)
    node = WebBridgeNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()