#!/usr/bin/env python3
"""Patch andino_gz GUI, URDF, Nav2 params, and RViz2 config for ROS 2 Jazzy."""
import os
import re
import sys
import yaml


ANDINO_LINKS = [
    "base_footprint",
    "base_link",
    "lidar_base_link",
    "battery_base_link",
    "caster_link",
    "left_wheel",
    "right_wheel",
    "left_motor",
    "right_motor",
    "rplidar_laser_link",
    "camera_link",
]

COLLISION_MONITOR_BLOCK = """
collision_monitor:
  ros__parameters:
    use_sim_time: True
    base_frame_id: "base_footprint"
    odom_frame_id: "odom"
    cmd_vel_in_topic: "cmd_vel_smoothed"
    cmd_vel_out_topic: "cmd_vel"
    state_topic: "collision_monitor_state"
    transform_tolerance: 0.2
    source_timeout: 1.0
    base_shift_correction: True
    stop_pub_timeout: 2.0
    polygons: ["FootprintApproach"]
    FootprintApproach:
      type: "polygon"
      action_type: "approach"
      footprint_topic: "/local_costmap/published_footprint"
      time_before_collision: 1.2
      simulation_time_step: 0.1
      min_points: 6
      visualize: False
      enabled: True
    observation_sources: ["scan"]
    scan:
      type: "scan"
      topic: "scan"
      min_height: 0.15
      max_height: 2.0
      enabled: True
"""

DOCKING_SERVER_BLOCK = """
docking_server:
  ros__parameters:
    use_sim_time: True
    controller_frequency: 50.0
    initial_perception_timeout: 5.0
    wait_charge_timeout: 5.0
    dock_approach_timeout: 30.0
    undock_linear_tolerance: 0.05
    undock_angular_tolerance: 0.1
    max_retries: 3
    base_frame: "base_link"
    fixed_frame: "odom"
    dock_backwards: false
    dock_prestaging_tolerance: 0.5
    dock_plugins: ['simple_charging_dock']
    simple_charging_dock:
      plugin: 'opennav_docking::SimpleChargingDock'
      docking_threshold: 0.05
      staging_x_offset: -0.7
      use_external_detection_pose: true
      use_battery_status: false
      use_stall_detection: false
      external_detection_timeout: 1.0
      external_detection_translation_x: -0.18
      external_detection_translation_y: 0.0
      external_detection_rotation_roll: -1.57
      external_detection_rotation_pitch: -1.57
      external_detection_rotation_yaw: 0.0
      filter_coef: 0.1
    controller:
      k_phi: 3.0
      k_delta: 2.0
      v_linear_min: 0.15
      v_linear_max: 0.15
      use_collision_detection: true
"""


def patch_default_config(config_path: str) -> None:
    """Tune Teleop velocities, enable KeyPublisher, and unpause Gazebo on startup."""
    with open(config_path, "r", encoding="utf-8") as f:
        text = f.read()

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

    new_text = new_text.replace("<start_paused>true</start_paused>", "<start_paused>false</start_paused>")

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


def patch_urdf(urdf_path: str) -> None:
    """Remove nonexistent caster joints from JointStatePublisher in andino_gz.urdf.xacro."""
    with open(urdf_path, "r", encoding="utf-8") as f:
        text = f.read()

    text = re.sub(r'\s*<joint_name>caster_wheel_joint</joint_name>', '', text)
    text = re.sub(r'\s*<joint_name>caster_rotation_joint</joint_name>', '', text)

    with open(urdf_path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Patched URDF config: {urdf_path}")


def patch_nav2_params(params_path: str) -> None:
    """Update nav2_params.yaml for ROS 2 Jazzy Nav2 compatibility and initial AMCL pose."""
    with open(params_path, "r", encoding="utf-8") as f:
        text = f.read()

    replacements = [
        ("nav2_navfn_planner/NavfnPlanner", "nav2_navfn_planner::NavfnPlanner"),
        ("nav2_behaviors/Spin", "nav2_behaviors::Spin"),
        ("nav2_behaviors/BackUp", "nav2_behaviors::BackUp"),
        ("nav2_behaviors/DriveOnHeading", "nav2_behaviors::DriveOnHeading"),
        ("nav2_behaviors/Wait", "nav2_behaviors::Wait"),
        ("nav2_behaviors/AssistedTeleop", "nav2_behaviors::AssistedTeleop"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)

    # Remove duplicate plugin_lib_names under bt_navigator (loaded automatically in Jazzy)
    text = re.sub(r"\n    plugin_lib_names:\n(?:      - .*\n)+", "\n", text)

    # Ensure global_costmap inflation_radius >= inscribed radius (0.225)
    text = text.replace(
        "        inflation_radius: 0.2\n      always_send_full_costmap: True",
        "        inflation_radius: 0.35\n      always_send_full_costmap: True",
    )

    # Ensure AMCL publishes map -> odom at spawn
    if "set_initial_pose:" not in text:
        text = text.replace(
            "amcl:\n  ros__parameters:\n    use_sim_time: True",
            (
                "amcl:\n  ros__parameters:\n    use_sim_time: True\n"
                "    set_initial_pose: true\n"
                "    initial_pose:\n"
                "      x: 0.0\n"
                "      y: 0.0\n"
                "      z: 0.0\n"
                "      yaw: 0.0"
            ),
        )

    if "collision_monitor:" not in text:
        text = text.rstrip() + "\n" + COLLISION_MONITOR_BLOCK
    if "docking_server:" not in text:
        text = text.rstrip() + "\n" + DOCKING_SERVER_BLOCK

    with open(params_path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Patched Nav2 params: {params_path}")


def patch_rviz_config(rviz_path: str) -> None:
    """Fix RobotModel QoS & links, TF frames, and ensure Nav2/SLAM displays exist."""
    with open(rviz_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    cfg["Visualization Manager"]["Global Options"]["Fixed Frame"] = "map"
    cfg["Window Geometry"]["Hide Left Dock"] = False
    cfg["Window Geometry"]["Displays"]["collapsed"] = False
    cfg["Visualization Manager"]["Views"]["Current"]["Distance"] = 12.0
    cfg["Visualization Manager"]["Views"]["Current"]["Pitch"] = 1.57

    displays = cfg["Visualization Manager"]["Displays"]
    for disp in displays:
        if disp.get("Name") == "RobotModel":
            disp["Description Topic"] = {
                "Depth": 5,
                "Durability Policy": "Transient Local",
                "History Policy": "Keep Last",
                "Reliability Policy": "Reliable",
                "Value": "/robot_description",
            }
            links = {
                "All Links Enabled": True,
                "Expand Joint Details": False,
                "Expand Link Details": False,
                "Expand Tree": False,
                "Link Tree Style": "Links in Alphabetic Order",
            }
            for link_name in ANDINO_LINKS:
                links[link_name] = {
                    "Alpha": 1,
                    "Show Axes": False,
                    "Show Trail": False,
                    "Value": True,
                }
            disp["Links"] = links
        elif disp.get("Name") == "TF":
            frames = {"All Enabled": True}
            for frame_name in ANDINO_LINKS + ["odom", "map"]:
                frames[frame_name] = {"Value": True}
            disp["Frames"] = frames
            disp["Tree"] = {
                "map": {
                    "odom": {
                        "base_link": {
                            "base_footprint": {},
                            "battery_base_link": {},
                            "camera_link": {},
                            "caster_link": {},
                            "left_motor": {},
                            "left_wheel": {},
                            "lidar_base_link": {
                                "rplidar_laser_link": {},
                            },
                            "right_motor": {},
                            "right_wheel": {},
                        }
                    }
                }
            }

    names = {d.get("Name") for d in displays}

    if "Map" not in names:
        displays.append({
            "Alpha": 0.7,
            "Class": "rviz_default_plugins/Map",
            "Color Scheme": "map",
            "Draw Behind": False,
            "Enabled": True,
            "Name": "Map",
            "Topic": {
                "Depth": 5,
                "Durability Policy": "Transient Local",
                "History Policy": "Keep Last",
                "Reliability Policy": "Reliable",
                "Value": "/map",
            },
            "Update Topic": {
                "Depth": 5,
                "Durability Policy": "Transient Local",
                "History Policy": "Keep Last",
                "Reliability Policy": "Reliable",
                "Value": "/map_updates",
            },
            "Use Timestamp": False,
            "Value": True,
        })

    if "Global Plan" not in names:
        displays.append({
            "Alpha": 1.0,
            "Buffer Length": 1,
            "Class": "rviz_default_plugins/Path",
            "Color": "25; 255; 0",
            "Enabled": True,
            "Head Diameter": 0.3,
            "Head Length": 0.2,
            "Length": 0.3,
            "Line Style": "Lines",
            "Line Width": 0.03,
            "Name": "Global Plan",
            "Offset": {"X": 0, "Y": 0, "Z": 0.02},
            "Pose Style": "None",
            "Radius": 0.03,
            "Shaft Diameter": 0.1,
            "Shaft Length": 0.1,
            "Topic": {
                "Depth": 5,
                "Durability Policy": "Volatile",
                "History Policy": "Keep Last",
                "Reliability Policy": "Reliable",
                "Value": "/plan",
            },
            "Value": True,
        })

    if "AMCL Particles" not in names:
        displays.append({
            "Alpha": 0.8,
            "Arrow Length": 0.2,
            "Axes Length": 0.3,
            "Axes Radius": 0.01,
            "Class": "rviz_default_plugins/PoseArray",
            "Color": "0; 200; 100",
            "Enabled": True,
            "Head Length": 0.07,
            "Head Radius": 0.03,
            "Name": "AMCL Particles",
            "Shaft Length": 0.15,
            "Shaft Radius": 0.01,
            "Shape": "Arrow (Flat)",
            "Topic": {
                "Depth": 5,
                "Durability Policy": "Volatile",
                "History Policy": "Keep Last",
                "Reliability Policy": "Best Effort",
                "Value": "/particle_cloud",
            },
            "Value": True,
        })

    if "Global Costmap" not in names:
        displays.append({
            "Alpha": 0.35,
            "Class": "rviz_default_plugins/Map",
            "Color Scheme": "costmap",
            "Draw Behind": False,
            "Enabled": True,
            "Name": "Global Costmap",
            "Topic": {
                "Depth": 5,
                "Durability Policy": "Transient Local",
                "History Policy": "Keep Last",
                "Reliability Policy": "Reliable",
                "Value": "/global_costmap/costmap",
            },
            "Update Topic": {
                "Depth": 5,
                "Durability Policy": "Transient Local",
                "History Policy": "Keep Last",
                "Reliability Policy": "Reliable",
                "Value": "/global_costmap/costmap_updates",
            },
            "Use Timestamp": False,
            "Value": True,
        })

    with open(rviz_path, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, default_flow_style=False)
    print(f"Patched RViz2 config: {rviz_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path/to/andino_gz_pkg_or_default.config>", file=sys.stderr)
        sys.exit(1)

    target = sys.argv[1]
    if os.path.isdir(target):
        gui_cfg = os.path.join(target, "config_gui", "default.config")
        urdf_cfg = os.path.join(target, "urdf", "andino_gz.urdf.xacro")
        nav2_cfg = os.path.join(target, "config", "nav2_params.yaml")
        rviz_cfg = os.path.join(target, "rviz", "andino_gz.rviz")
        if os.path.isfile(gui_cfg):
            patch_default_config(gui_cfg)
        if os.path.isfile(urdf_cfg):
            patch_urdf(urdf_cfg)
        if os.path.isfile(nav2_cfg):
            patch_nav2_params(nav2_cfg)
        if os.path.isfile(rviz_cfg):
            patch_rviz_config(rviz_cfg)
    else:
        patch_default_config(target)
