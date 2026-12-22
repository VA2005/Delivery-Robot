# Delivery Robot - ROS 2 Core Module

This package contains the central Mission Manager (FSM), the Dynamic QR Code Display for the robot's physical screen, and the Web Bridge that connects the ROS 2 ecosystem to the FastAPI backend.

## 1. Dependencies

This package requires **ROS 2 Humble** (Ubuntu 22.04) and the following Python libraries:
```bash
pip3 install "qrcode[pil]" opencv-python websockets gpiozero pigpio
```
*(Note for Raspberry Pi: Install OpenCV via `sudo apt install python3-opencv` instead of pip to save build time and avoid Qt font errors).*

## 2. Building the Package

Clone this repository into the `src` folder of your ROS 2 workspace, then build it:
```bash
cd ~/delivery_robot_ws/src
git clone <YOUR_GITHUB_REPO_URL> delivery_core
cd ~/delivery_robot_ws
colcon build --packages-select delivery_core
source install/setup.bash
```

## 3. Running the System

Start all four nodes (Mission Manager, QR Display, Web Bridge, and Servo) simultaneously using the launch file:
```bash
export DISPLAY=:0  # Required on Raspberry Pi for the QR window to render physically
ros2 launch delivery_core delivery_core.launch.py
```

### Changing the FastAPI WebSocket URL
By default, the Web Bridge connects to `ws://localhost:8000/ws/robot`. To point the robot to the production cloud server or a teammate's laptop, override the parameter at launch:
```bash
ros2 launch delivery_core delivery_core.launch.py fastapi_ws_url:="wss://your-cloud-server.com/ws/robot"
```

### Running the compartment servos (Raspberry Pi)

| Compartment | GPIO (BCM) | Physical pin |
|---|---|---|
| 1 | 18 | 12 |
| 2 | 19 | 35 |

Power the servos from a separate 5 V supply and connect its GND to a GND pin on the Pi.

`servo_node` needs the `pigpiod` daemon. Ubuntu 22.04 does not package it, so build it once:
```bash
sudo apt install build-essential git
git clone https://github.com/joan2937/pigpio && cd pigpio
make && sudo make install && sudo ldconfig
```

Start the daemon after every boot, before the launch file:
```bash
sudo pigpiod
```

Test one compartment without the server (it opens to 90 degrees, then closes after 8 seconds):
```bash
ros2 run delivery_core servo_node
# in a second terminal, after sourcing install/setup.bash
ros2 topic pub --once /unlock_compartment std_msgs/msg/Int32 "{data: 1}"
```

**Buzzers (optional):** connect one active buzzer per compartment and pass the BCM pins, for example `ros2 launch delivery_core delivery_core.launch.py buzzer_pin_1:=23 buzzer_pin_2:=24`. Only the buzzer of the compartment that moves sounds: two beeps when it opens, one when it closes. If you only have one buzzer, pass the same pin twice. The default `-1` means no buzzer.

Step-by-step test guide: [TESTING.md](TESTING.md).

To change the angle or the time, run `ros2 run delivery_core servo_node --ros-args -p open_angle:=80.0 -p hold_seconds:=5.0`.

Without `pigpiod` (for example on a laptop), `servo_node` exits with an error and the other nodes keep running. Do not run `robot/robot_bridge.py` at the same time: both would drive the same pins.

## 4. System Architecture

* **`mission_manager_node`**: Manages states (`IDLE` -> `TO_CANTEEN` -> `LOADING` -> `TO_DELIVERY` -> `AWAITING_PICKUP`). Listens to `/mission_event` and broadcasts `/robot_state`.
* **`qr_display_node`**: Pops up a local OpenCV window when the robot enters `AWAITING_PICKUP`. Generates a time-restricted token that rotates every 30 seconds and publishes it to `/qr_token`.
* **`web_bridge_node`**: Maintains an async WebSocket connection to FastAPI. Publishes the compartment number from `UNLOCK_COMMAND` (or `UNLOCK`) to `/unlock_compartment`, and new orders (`START_ORDER`) and `LOAD_COMPLETE` to `/mission_event`.
* **`servo_node`**: Listens to `/unlock_compartment`, opens that compartment's servo, and closes it after `hold_seconds` (8 s). Beeps that compartment's buzzer if `buzzer_pin_1` / `buzzer_pin_2` is set.
