import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Int32


class MissionManagerNode(Node):
    def __init__(self):
        super().__init__('mission_manager_node')

        self.states = [
            'IDLE',
            'TO_CANTEEN',
            'LOADING',
            'TO_DELIVERY',
            'AWAITING_PICKUP'
        ]
        self.current_state = 'IDLE'

        # Track both compartments independently (Module 1 spec)
        self.compartments = {
            1: 'EMPTY',
            2: 'EMPTY'
        }

        self.state_pub = self.create_publisher(String, '/robot_state', 10)

        self.event_sub = self.create_subscription(
            String, '/mission_event', self.event_callback, 10
        )
        self.unlock_sub = self.create_subscription(
            Int32, '/unlock_compartment', self.compartment_unlock_callback, 10
        )

        self.timer = self.create_timer(1.0, self.publish_state)
        self.get_logger().info('Mission Manager initialized (Dual-Compartment Mode).')

    def publish_state(self):
        msg = String()
        msg.data = self.current_state
        self.state_pub.publish(msg)

    def log_compartments(self):
        self.get_logger().info(
            f'Compartments -> [Box 1: {self.compartments[1]} | Box 2: {self.compartments[2]}]'
        )

    def transition_to(self, new_state: str):
        if new_state in self.states and new_state != self.current_state:
            self.get_logger().info(f'State Transition: {self.current_state} -> {new_state}')
            self.current_state = new_state
            self.publish_state()

    def event_callback(self, msg: String):
        raw_event = msg.data.strip().upper()
        self.get_logger().info(f'Received mission event: {raw_event}')

        # Parse optional compartment suffix (e.g., "ORDER_CREATED:2" or "LOAD_COMPLETE:1")
        if ':' in raw_event:
            event, comp_str = raw_event.split(':', 1)
            comp_id = int(comp_str) if comp_str.isdigit() else None
        else:
            event, comp_id = raw_event, None

        # 1. ORDER CREATED: Only accept if in IDLE or TO_CANTEEN and a compartment is EMPTY
        if event in ['START_ORDER', 'ORDER_CREATED']:
            if self.current_state not in ['IDLE', 'TO_CANTEEN']:
                self.get_logger().warn(
                    f'Ignored new order: Robot is already in {self.current_state} (cannot turn back).'
                )
                return

            # Assign the requested compartment (or find the first free one)
            target_comp = None
            if comp_id in self.compartments and self.compartments[comp_id] == 'EMPTY':
                target_comp = comp_id
            elif comp_id is None:
                for cid in [1, 2]:
                    if self.compartments[cid] == 'EMPTY':
                        target_comp = cid
                        break

            if target_comp is None:
                self.get_logger().warn('Ignored new order: No EMPTY compartment available!')
                return

            self.compartments[target_comp] = 'RESERVED'
            self.get_logger().info(f'Accepted order into Compartment {target_comp}.')
            self.log_compartments()

            if self.current_state == 'IDLE':
                self.transition_to('TO_CANTEEN')

        # 2. ARRIVED AT CANTEEN
        elif self.current_state == 'TO_CANTEEN' and event == 'ARRIVED_CANTEEN':
            self.transition_to('LOADING')

        # 3. LOADING COMPLETE
        elif self.current_state in ['TO_CANTEEN', 'LOADING'] and event == 'LOAD_COMPLETE':
            if comp_id in self.compartments and self.compartments[comp_id] == 'RESERVED':
                self.compartments[comp_id] = 'LOADED'
            else:
                # If no specific compartment was passed, mark all RESERVED boxes as LOADED
                for cid in [1, 2]:
                    if self.compartments[cid] == 'RESERVED':
                        self.compartments[cid] = 'LOADED'
            self.log_compartments()

            # Only depart for delivery once all RESERVED compartments have been LOADED
            if 'RESERVED' not in self.compartments.values() and 'LOADED' in self.compartments.values():
                self.transition_to('TO_DELIVERY')
            else:
                self.get_logger().info('Waiting for remaining RESERVED compartment to be loaded...')

        # 4. ARRIVED AT DELIVERY POINT
        elif self.current_state == 'TO_DELIVERY' and event == 'ARRIVED_DELIVERY':
            self.transition_to('AWAITING_PICKUP')

        # 5. MANUAL GLOBAL UNLOCK OVERRIDE
        elif self.current_state == 'AWAITING_PICKUP' and event == 'UNLOCK_COMMAND':
            self.compartments = {1: 'EMPTY', 2: 'EMPTY'}
            self.log_compartments()
            self.transition_to('IDLE')

    def compartment_unlock_callback(self, msg: Int32):
        comp_id = msg.data
        if comp_id not in self.compartments:
            return

        if self.current_state != 'AWAITING_PICKUP':
            self.get_logger().warn(
                f'Unlock received for Box {comp_id} while in {self.current_state}!'
            )

        self.compartments[comp_id] = 'UNLOCKED'
        self.get_logger().info(
            f'>>> HARDWARE UART ACTION: Unlocking Compartment {comp_id} <<<'
        )
        self.log_compartments()

        # Check if the other compartment still holds a LOADED order (2-person case)
        remaining_loaded = [
            cid for cid, status in self.compartments.items()
            if status == 'LOADED'
        ]

        if remaining_loaded:
            self.get_logger().info(
                f'Compartment(s) {remaining_loaded} still LOADED for next recipient. '
                f'Staying in AWAITING_PICKUP.'
            )
        else:
            self.get_logger().info(
                'All loaded compartments unlocked! Resetting and returning to IDLE.'
            )
            self.compartments = {1: 'EMPTY', 2: 'EMPTY'}
            self.transition_to('IDLE')


def main(args=None):
    rclpy.init(args=args)
    node = MissionManagerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()