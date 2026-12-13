# ros2-fleet-bridge

A ROS 2 node that sends robot heartbeats to [VnRobo Fleet Monitor](https://app.vnrobo.com). It reads telemetry from configurable ROS 2 topics and sends it over HTTPS.

## Install from source

For a released example, use the [Fleet Python and ROS 2 guide](https://github.com/VnRobo/vnrobo-agent#4-run-the-examples-with-the-installed-wheel). To test this draft, check out the PR branch below. With ROS 2 and its build tools available, source your ROS 2 environment and build the package in a workspace.

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone --branch codex/device-token-heartbeat-20261210 https://github.com/VnRobo/ros2-fleet-bridge
cd ~/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --packages-select vnrobo_fleet_bridge
source install/setup.bash
```

The package uses the `requests` dependency declared for rosdep.

## Connect a robot

1. Add a robot in Fleet Monitor. Open its detail page and copy the numeric ID from the URL.
2. Open **Device access** to create a token for that robot. Ask a workspace admin to create one if you cannot.
3. Run the following in the same Bash shell. Replace `42` with your robot's ID and paste its token at the hidden prompt.

```bash
export VNROBO_ROBOT_ID=42
read -rsp 'Device token: ' VNROBO_DEVICE_TOKEN
printf '\n'
export VNROBO_DEVICE_TOKEN
ros2 launch vnrobo_fleet_bridge fleet_bridge.launch.py
```

Allow one heartbeat interval, then check **Last Heartbeat** on the robot's detail page. The bridge sends requests to `https://app.vnrobo.com/api/robots/{id}/heartbeat` using that robot's token.

To migrate from the legacy configuration, remove `api_key` and `endpoint` settings. Use the numeric Fleet Monitor ID and set `VNROBO_DEVICE_TOKEN` in the bridge process environment. Keep the token out of ROS parameters and source control.

### Override topics or use a parameter file

```bash
ros2 launch vnrobo_fleet_bridge fleet_bridge.launch.py \
    robot_id:=42 \
    topic_battery:=/go2/battery \
    topic_cmd_vel:=/go2/cmd_vel \
    heartbeat_interval:=15
```

With the environment variables from the setup above, you can also use the installed example parameter file.

```bash
ros2 run vnrobo_fleet_bridge fleet_bridge --ros-args \
    --params-file "$(ros2 pkg prefix --share vnrobo_fleet_bridge)/config/default_params.yaml"
```

| Parameter | Default | Purpose |
|---|---|---|
| `robot_id` | Empty | Numeric Fleet Monitor ID. Falls back to `VNROBO_ROBOT_ID`. |
| `robot_name` | Empty | Local display name in the telemetry payload, with optional URDF detection. |
| `heartbeat_interval` | `30` | Positive interval in seconds. |

## Telemetry

The battery and odometry subscribers use the ROS 2 sensor data profile. They accept both best-effort and reliable publishers. Test with a dedicated robot ID. A heartbeat updates the online state and can replace existing telemetry.

| Parameter | Default topic | Data sent |
|---|---|---|
| `topic_battery` | `/battery_state` | Integer battery percentage when available. |
| `topic_diagnostics` | `/diagnostics` | Error or stale diagnostics set the heartbeat status to `error`. |
| `topic_cmd_vel` | `/cmd_vel` | Fresh commands add moving or idle state to the telemetry payload. |
| `topic_odom` | `/odom` | Local odometry coordinates in the payload. |
| `topic_robot_description` | `/robot_description` | Robot name in the payload. |

## Tests

The tests exercise the heartbeat against a local HTTP server and simulate the ROS 2 callbacks. They run without ROS or Fleet Monitor credentials.

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
