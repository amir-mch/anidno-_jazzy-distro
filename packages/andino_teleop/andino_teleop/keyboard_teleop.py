#!/usr/bin/env python3
import select
import sys
import termios
import tty

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist

BANNER = """
===================================================
  Andino Keyboard Teleop (ROS 2 Jazzy)
===================================================
  Move:   Arrow Keys (↑ ↓ ← →)  OR  W/A/S/D  OR  I/J/,/L
  Stop:   Space  or  k
  Speed:  +/= (increase)  |  - (decrease)
  Quit:   q  or  Ctrl+C
===================================================
"""


def get_key(settings, timeout=0.1):
    tty.setraw(sys.stdin.fileno())
    rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    key = ''
    if rlist:
        ch1 = sys.stdin.read(1)
        if ch1 == '\x1b':
            # Escape sequence for arrow keys
            rlist2, _, _ = select.select([sys.stdin], [], [], 0.02)
            if rlist2:
                ch2 = sys.stdin.read(1)
                if ch2 == '[':
                    rlist3, _, _ = select.select([sys.stdin], [], [], 0.02)
                    if rlist3:
                        ch3 = sys.stdin.read(1)
                        key = '\x1b[' + ch3
        else:
            key = ch1
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    return key


class KeyboardTeleop(Node):
    def __init__(self):
        super().__init__('andino_keyboard_teleop')
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.linear_speed = 0.45
        self.angular_speed = 1.4

    def send(self, linear: float, angular: float):
        msg = Twist()
        msg.linear.x = linear
        msg.angular.z = angular
        self.pub.publish(msg)


def main(args=None):
    settings = termios.tcgetattr(sys.stdin)
    rclpy.init(args=args)
    node = KeyboardTeleop()

    print(BANNER)
    print(f'Current speeds -> linear: {node.linear_speed:.2f} m/s, angular: {node.angular_speed:.2f} rad/s')

    try:
        while rclpy.ok():
            key = get_key(settings)
            if not key:
                continue

            if key in ('\x1b[A', 'w', 'W', 'i', 'I'):
                node.send(node.linear_speed, 0.0)
            elif key in ('\x1b[B', 's', 'S', ','):
                node.send(-node.linear_speed, 0.0)
            elif key in ('\x1b[D', 'a', 'A', 'j', 'J'):
                node.send(0.0, node.angular_speed)
            elif key in ('\x1b[C', 'd', 'D', 'l', 'L'):
                node.send(0.0, -node.angular_speed)
            elif key in (' ', 'k', 'K'):
                node.send(0.0, 0.0)
            elif key in ('+', '='):
                node.linear_speed = min(1.5, node.linear_speed + 0.05)
                node.angular_speed = min(3.0, node.angular_speed + 0.15)
                print(f'Speed up -> linear: {node.linear_speed:.2f}, angular: {node.angular_speed:.2f}')
            elif key == '-':
                node.linear_speed = max(0.1, node.linear_speed - 0.05)
                node.angular_speed = max(0.3, node.angular_speed - 0.15)
                print(f'Speed down -> linear: {node.linear_speed:.2f}, angular: {node.angular_speed:.2f}')
            elif key in ('q', 'Q', '\x03'):
                break
    except Exception as exc:
        print(f'Error: {exc}')
    finally:
        node.send(0.0, 0.0)
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
