#!/usr/bin/env python3
"""Patch andino_gz GUI config for responsive Teleop & KeyPublisher keyboard control."""
import re
import sys


def patch_default_config(config_path: str) -> None:
    with open(config_path, "r", encoding="utf-8") as f:
        text = f.read()

    # 1. Tune Teleop plugin max_forward_vel and max_yaw_vel
    teleop_pattern = re.compile(
        r'(<plugin\b[^>]*filename="Teleop"[^>]*>)(.*?)(</plugin>)',
        re.DOTALL,
    )

    def update_teleop(match: re.Match) -> str:
        open_tag, body, close_tag = match.groups()
        body = re.sub(r'\s*<max_forward_vel>.*?</max_forward_vel>', '', body, flags=re.DOTALL)
        body = re.sub(r'\s*<max_yaw_vel>.*?</max_yaw_vel>', '', body, flags=re.DOTALL)
        body = body.rstrip() + "\n    <max_forward_vel>0.6</max_forward_vel>\n    <max_yaw_vel>1.5</max_yaw_vel>\n"
        return f"{open_tag}{body}{close_tag}"

    new_text, count = teleop_pattern.subn(update_teleop, text)
    if count == 0:
        print(f"Warning: Teleop plugin block not found in {config_path}")

    # 2. Add KeyPublisher plugin if not already present
    if 'filename="KeyPublisher"' not in new_text:
        key_pub_block = (
            '\n<!-- Key Publisher -->\n'
            '<plugin filename="KeyPublisher" name="Key publisher">\n'
            '    <gz-gui>\n'
            '        <property key="state" type="string">docked_collapsed</property>\n'
            '    </gz-gui>\n'
            '</plugin>\n'
        )
        new_text = new_text.rstrip() + "\n" + key_pub_block

    with open(config_path, "w", encoding="utf-8") as f:
        f.write(new_text)

    print(f"Patched Gazebo GUI config: {config_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path/to/default.config>", file=sys.stderr)
        sys.exit(1)
    patch_default_config(sys.argv[1])
