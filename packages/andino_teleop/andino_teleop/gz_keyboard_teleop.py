#!/usr/bin/env python3
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32


# Qt::Key and ASCII key codes emitted by Gazebo KeyPublisher on /keyboard/keypress
KEY_UP = 16777235
KEY_DOWN = 16777237
KEY_LEFT = 16777234
KEY_RIGHT = 16777236
KEY_SPACE = 32

FORWARD_KEYS = {KEY_UP, ord('w'), ord('W'), ord('i'), ord('I')}
BACKWARD_KEYS = {KEY_DOWN, ord('s'), ord('S'), ord(',')}
LEFT_KEYS = {KEY_LEFT, ord('a'), ord('A'), ord('j'), ord('J')}
RIGHT_KEYS = {KEY_RIGHT, ord('d'), ord('D'), ord('l'), ord('L')}
STOP_KEYS = {KEY_SPACE, ord('k'), ord('K')}


class GzKeyboardTeleop(Node):
    """Translates Gazebo KeyPublisher keystrokes into /cmd_vel Twist commands."""

    def __init__(self):
        super().__init__('gz_keyboard_teleop')
        self.declare_parameter('linear_speed', 0.45)
        self.declare_parameter('angular_speed', 1.4)
        self.declare_parameter('hold_timeout', 0.35)

        self.linear_speed = float(self.get_parameter('linear_speed').value)
        self.angular_speed = float(self.get_parameter('angular_speed').value)
        self.hold_timeout = float(self.get_parameter('hold_timeout').value)

        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.sub = self.create_subscription(Int32, '/keyboard/keypress', self.on_key, 10)
        self.timer = self.create_timer(0.05, self.publish_loop)

        self.current_linear = 0.0
        self.current_angular = 0.0
        self.last_key_time = 0.0
        self.active = False

        self.get_logger().info(
            'Gazebo Keyboard Teleop ready (Arrow keys, WASD, IJKL, Space=Stop).'
        )

    def on_key(self, msg: Int32):
        key = msg.data
        now = time.monotonic()

        if key in FORWARD_KEYS:
            self.current_linear = self.linear_speed
            self.current_angular = 0.0
            self.last_key_time = now
            self.active = True
        elif key in BACKWARD_KEYS:
            self.current_linear = -self.linear_speed
            self.current_angular = 0.0
            self.last_key_time = now
            self.active = True
        elif key in LEFT_KEYS:
            self.current_linear = 0.0
            self.current_angular = self.angular_speed
            self.last_key_time = now
            self.active = True
        elif key in RIGHT_KEYS:
            self.current_linear = 0.0
            self.current_angular = -self.angular_speed
            self.last_key_time = now
            self.active = True
        elif key in STOP_KEYS:
            self.current_linear = 0.0
            self.current_angular = 0.0
            self.active = True
            self.last_key_time = now
            self._send_twist(0.0, 0.0)
            self.active = False

    def publish_loop(self):
        if not self.active:
            return
        if time.monotonic() - self.last_key_time > self.hold_timeout:
            self.current_linear = 0.0
            self.current_angular = 0.0
            self._send_twist(0.0, 0.0)
            self.active = False
            return
        self._send_twist(self.current_linear, self.current_angular)

    def _send_twist(self, linear: float, angular: float):
        twist = Twist()
        twist.linear.x = linear
        twist.angular.z = angular
        self.pub.publish(twist)


def main(args=None):
    rclpy.init(args=args)
    node = GzKeyboardTeleop()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node._send_twist(0.0, 0.0)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
