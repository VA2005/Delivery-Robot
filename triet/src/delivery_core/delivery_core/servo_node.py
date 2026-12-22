import time

import rclpy
from gpiozero import AngularServo, Buzzer
from gpiozero.pins.pigpio import PiGPIOFactory
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Int32

SERVO_PINS = {1: 18, 2: 19}  # compartment -> GPIO (BCM numbering)
CLOSED_ANGLE = 0


class ServoNode(Node):
    def __init__(self):
        super().__init__('servo_node')

        self.declare_parameter('open_angle', 90.0)
        self.declare_parameter('hold_seconds', 8.0)
        self.declare_parameter('buzzer_pin', -1)  # BCM number, -1 = no buzzer
        self.open_angle = self.get_parameter('open_angle').value
        self.hold_seconds = self.get_parameter('hold_seconds').value
        buzzer_pin = self.get_parameter('buzzer_pin').value

        factory = PiGPIOFactory()  # needs the pigpiod daemon to be running
        self.servos = {
            comp_id: AngularServo(
                pin, initial_angle=CLOSED_ANGLE, min_angle=0, max_angle=180,
                min_pulse_width=0.0005, max_pulse_width=0.0025, pin_factory=factory)
            for comp_id, pin in SERVO_PINS.items()
        }
        self.buzzer = Buzzer(buzzer_pin, pin_factory=factory) if buzzer_pin >= 0 else None
        self.close_timers = {}

        self.create_subscription(Int32, '/unlock_compartment', self.unlock_callback, 10)
        self.get_logger().info(
            f'Servo Node ready. Compartment pins: {SERVO_PINS}, buzzer pin: {buzzer_pin}')

    def unlock_callback(self, msg: Int32):
        comp_id = msg.data
        if comp_id not in self.servos:
            self.get_logger().warn(f'Ignored unlock for unknown compartment {comp_id}')
            return

        self.servos[comp_id].angle = self.open_angle
        self.beep(2)
        self.get_logger().info(f'Compartment {comp_id} OPEN for {self.hold_seconds}s')

        # A repeated unlock restarts the countdown
        self.cancel_timer(comp_id)
        self.close_timers[comp_id] = self.create_timer(
            self.hold_seconds, lambda: self.close_compartment(comp_id))

    def close_compartment(self, comp_id: int):
        self.cancel_timer(comp_id)
        self.servos[comp_id].angle = CLOSED_ANGLE
        self.beep(1)
        self.get_logger().info(f'Compartment {comp_id} CLOSED')

    def beep(self, times: int):
        if self.buzzer:
            self.buzzer.beep(on_time=0.2, off_time=0.2, n=times)

    def cancel_timer(self, comp_id: int):
        timer = self.close_timers.pop(comp_id, None)
        if timer:
            self.destroy_timer(timer)

    def close_all(self):
        if self.buzzer:
            self.buzzer.close()
        for servo in self.servos.values():
            servo.angle = CLOSED_ANGLE
        time.sleep(0.5)  # let the servos reach the closed position
        for servo in self.servos.values():
            servo.close()


def main(args=None):
    rclpy.init(args=args)
    node = ServoNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.close_all()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
