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
        self.open_angle = self.get_parameter('open_angle').value
        self.hold_seconds = self.get_parameter('hold_seconds').value
        # BCM pin of each compartment's buzzer, -1 = no buzzer
        buzzer_pins = {
            comp_id: self.declare_parameter(f'buzzer_pin_{comp_id}', -1).value
            for comp_id in SERVO_PINS
        }

        factory = PiGPIOFactory()  # needs the pigpiod daemon to be running
        self.servos = {
            comp_id: AngularServo(
                pin, initial_angle=CLOSED_ANGLE, min_angle=0, max_angle=180,
                min_pulse_width=0.0005, max_pulse_width=0.0025, pin_factory=factory)
            for comp_id, pin in SERVO_PINS.items()
        }
        # Both compartments may share one buzzer by using the same pin
        buzzers = {
            pin: Buzzer(pin, pin_factory=factory)
            for pin in set(buzzer_pins.values()) if pin >= 0
        }
        self.buzzers = {comp_id: buzzers.get(pin) for comp_id, pin in buzzer_pins.items()}
        self.close_timers = {}

        self.create_subscription(Int32, '/unlock_compartment', self.unlock_callback, 10)
        self.get_logger().info(
            f'Servo Node ready. Compartment pins: {SERVO_PINS}, buzzer pins: {buzzer_pins}')

    def unlock_callback(self, msg: Int32):
        comp_id = msg.data
        if comp_id not in self.servos:
            self.get_logger().warn(f'Ignored unlock for unknown compartment {comp_id}')
            return

        self.servos[comp_id].angle = self.open_angle
        self.beep(comp_id, 2)
        self.get_logger().info(f'Compartment {comp_id} OPEN for {self.hold_seconds}s')

        # A repeated unlock restarts the countdown
        self.cancel_timer(comp_id)
        self.close_timers[comp_id] = self.create_timer(
            self.hold_seconds, lambda: self.close_compartment(comp_id))

    def close_compartment(self, comp_id: int):
        self.cancel_timer(comp_id)
        self.servos[comp_id].angle = CLOSED_ANGLE
        self.beep(comp_id, 1)
        self.get_logger().info(f'Compartment {comp_id} CLOSED')

    def beep(self, comp_id: int, times: int):
        if self.buzzers[comp_id]:
            self.buzzers[comp_id].beep(on_time=0.2, off_time=0.2, n=times)

    def cancel_timer(self, comp_id: int):
        timer = self.close_timers.pop(comp_id, None)
        if timer:
            self.destroy_timer(timer)

    def close_all(self):
        for buzzer in self.buzzers.values():
            if buzzer:
                buzzer.close()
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
