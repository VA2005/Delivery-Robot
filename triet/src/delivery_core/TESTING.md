# Testing the servos and buzzers on the Raspberry Pi

Work from top to bottom. If a step fails, stop and check the troubleshooting table at the end.

## 0. Preparation

Check the Pi model. **pigpio does not work on the Pi 5**, so stop and report back if you have one.
```bash
cat /proc/device-tree/model
```

Wire everything with the Pi powered off:

| Device | Signal wire | Power |
|---|---|---|
| Compartment 1 servo | GPIO 18 (physical pin 12) | Separate 5 V supply |
| Compartment 2 servo | GPIO 19 (physical pin 35) | Separate 5 V supply |
| Compartment 1 active buzzer, if any | GPIO 23 (physical pin 16) or another free pin | Depends on the buzzer |
| Compartment 2 active buzzer, if any | GPIO 24 (physical pin 18) or another free pin | Depends on the buzzer |

Connect the GND of the 5 V supply to a GND pin on the Pi. GPIO pins only tolerate 3.3 V, so never connect 5 V to one.

Detach the compartment lids from the servos for the first run to avoid jamming them.

## 1. Get the code and build it

```bash
git clone -b servo-unlock https://github.com/VA2005/Delivery-Robot.git
cd Delivery-Robot/triet
source /opt/ros/humble/setup.bash
pip3 install "qrcode[pil]" websockets gpiozero pigpio
sudo apt install python3-opencv
colcon build --packages-select delivery_core
source install/setup.bash
```

If the `pigpiod` command is missing, install it as described in "Running the compartment servos" in the [README](README.md).

Run both `source` commands again in every new terminal.

## 2. Test the hardware without ROS

```bash
sudo pigpiod
pigs s 18 1500   # servo 1 moves to 90 degrees
pigs s 18 500    # servo 1 returns to 0 degrees
pigs s 18 0      # stop sending pulses
```
Repeat with `19` for servo 2. For buzzer 1: `pigs w 23 1` turns it on, `pigs w 23 0` turns it off. Use `24` for buzzer 2.

If this step fails, the problem is the wiring, the power or the servo, not the code.

## 3. Test servo_node

Terminal 1 (leave out `--ros-args ...` if there are no buzzers, or use the same pin twice if there is only one):
```bash
ros2 run delivery_core servo_node --ros-args -p buzzer_pin_1:=23 -p buzzer_pin_2:=24
```
Wait for `Servo Node ready`.

Terminal 2:
```bash
ros2 topic pub --once /unlock_compartment std_msgs/msg/Int32 "{data: 1}"
```

| Test | Expected result |
|---|---|
| Send `1` | Servo 1 opens to 90 degrees and buzzer 1 beeps twice. After 8 seconds it closes and buzzer 1 beeps once. Buzzer 2 stays silent |
| Send `2` | The same for servo 2 and buzzer 2, while servo 1 and buzzer 1 do nothing |
| Send `1`, then `1` again 4 seconds later | Closes 8 seconds after the second message |
| Send `3` | No servo moves, the log shows `Ignored unlock` |
| Send `1`, then press Ctrl+C while it is open | The servo closes before the node exits |

Press Ctrl+C in terminal 1 before going on to step 4.

## 4. Test the full flow with the server

On a laptop on the same Wi-Fi as the Pi, in the `server` folder:
```bash
python seed.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

On the Pi, replace `LAPTOP_IP` with the laptop's IP address. Do not use `localhost`, because the phone must be able to open this address too:
```bash
export DISPLAY=:0
ros2 launch delivery_core delivery_core.launch.py \
  server_base_url:=http://LAPTOP_IP:8000 \
  fastapi_ws_url:=ws://LAPTOP_IP:8000/ws/robot \
  buzzer_pin_1:=23 buzzer_pin_2:=24
```
Leave out the `buzzer_pin` arguments if there are no buzzers. If the server uses its own `ROBOT_KEY`, add a matching `robot_key:=...`.

1. Open `http://LAPTOP_IP:8000/dispatch.html`, sign in as `admin01` / `admin123` and create an order for `10423005`. The log must show `IDLE -> TO_CANTEEN`.
2. Click **Mark loaded**. The log must show `TO_CANTEEN -> TO_DELIVERY`.
3. The robot does not report its arrival yet, so send it by hand:
   ```bash
   ros2 topic pub --once /mission_event std_msgs/msg/String "{data: ARRIVED_DELIVERY}"
   ```
   The QR code must appear on the Pi's screen.
4. Scan it with a phone and sign in as `10423005` / `pass001`. Only the compartment of that order must open, then close after 8 seconds.
5. On the dispatch page, click **Mark collected** to free the compartment.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Can't connect to pigpio at localhost(8888)` | `sudo pigpiod` is not running |
| `sudo: pigpiod: command not found` | pigpio is not installed, see the README |
| The log says `OPEN` but the servo does not move | Wrong pin, no power or no common GND. Repeat step 2 |
| The servo jitters or the Pi reboots | The servo is powered from the Pi. Use a separate 5 V supply |
| The servo turns too far or not far enough | Try `-p open_angle:=80.0` in step 3 |
| The buzzer sounds constantly or is inverted | It is an active-low buzzer. Report it so the code can be changed |
| `WebSocket disconnected` repeats | Wrong IP, the laptop's firewall blocks port 8000, or `robot_key` does not match |
| `Failed to fetch QR token` | Wrong `server_base_url` or `robot_key` |
| `Ignored new order` | The robot is not in `IDLE` or `TO_CANTEEN`. Restart the launch file and create a new order |

## When reporting a problem, include

- The Pi model and operating system (`cat /etc/os-release`)
- Which step failed and what you saw happen
- The full log from the ROS terminal. Remove the `key=...` value from the `Web Bridge connecting to` line if it is a real key
