import time
import json
import ssl
import urllib.request
import qrcode
import numpy as np
import cv2
import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Int32


class QRDisplayNode(Node):
    def __init__(self):
        super().__init__('qr_display_node')

        self.declare_parameter('server_base_url', 'http://localhost:8000')
        self.declare_parameter('robot_key', 'dev-robot-key')
        self.declare_parameter('rotation_interval', 50.0)

        self.server_base_url = self.get_parameter('server_base_url').value.rstrip('/')
        self.robot_key = self.get_parameter('robot_key').value
        self.rotation_interval = self.get_parameter('rotation_interval').value

        self.ssl_ctx = ssl.create_default_context()
        self.ssl_ctx.check_hostname = False
        self.ssl_ctx.verify_mode = ssl.CERT_NONE

        self.robot_state = 'IDLE'
        self.last_rotation_time = 0.0
        self.window_open = False

        self.state_sub = self.create_subscription(
            String, '/robot_state', self.state_callback, 10
        )
        self.unlock_sub = self.create_subscription(
            Int32, '/unlock_compartment', self.unlock_callback, 10
        )

        self.ui_timer = self.create_timer(0.1, self.ui_loop)
        self.get_logger().info(f'QR Display Node ready. Server: {self.server_base_url}')

    def state_callback(self, msg: String):
        self.robot_state = msg.data

    def unlock_callback(self, msg: Int32):
        # Wait 0.3s to see if both compartments unlocked (1 person w/ 2 orders -> IDLE).
        # If still in AWAITING_PICKUP after 0.3s (2 people w/ 2 orders), fetch a new QR token!
        self.get_logger().info(
            f'Compartment {msg.data} unlocked. Scheduling QR refresh if another order remains...'
        )
        self.last_rotation_time = (time.time() - self.rotation_interval) + 0.3

    def fetch_jwt_token_from_server(self) -> str | None:
        base_url = self.server_base_url.rstrip('/')
        url = f"{base_url}/api/qr/token"
        headers = {
            'X-Robot-Key': self.robot_key,
            'User-Agent': 'ROS2-QRDisplayNode/1.0'
        }
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=5.0) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                if isinstance(data, dict):
                    return data.get('token')
                return str(data).strip('"')
        except Exception as e:
            self.get_logger().error(f'Failed to fetch QR token from {url}: {e}')
            return None

    def generate_and_show_qr(self):
        token = self.fetch_jwt_token_from_server()
        if not token:
            return

        login_url = f"{self.server_base_url}/login.html?t={token}"
        self.get_logger().info(f'Rendered new QR URL: {login_url}')

        qr = qrcode.QRCode(version=1, box_size=8, border=4)
        qr.add_data(login_url)
        qr.make(fit=True)
        pil_img = qr.make_image(fill_color="black", back_color="white").convert('RGB')

        cv_img = np.array(pil_img)
        cv2.imshow("Robot Display - Scan to Unlock", cv_img)
        self.window_open = True

    def ui_loop(self):
        if self.robot_state == 'AWAITING_PICKUP':
            now = time.time()
            if (now - self.last_rotation_time) >= self.rotation_interval:
                self.generate_and_show_qr()
                self.last_rotation_time = now
            cv2.waitKey(1)
        else:
            if self.window_open:
                cv2.destroyAllWindows()
                self.window_open = False
                self.last_rotation_time = 0.0


def main(args=None):
    rclpy.init(args=args)
    node = QRDisplayNode()
    rclpy.spin(node)
    cv2.destroyAllWindows()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()