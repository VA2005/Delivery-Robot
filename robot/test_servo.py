# test_servo.py - moves one servo to 0, 90, then back to 0 degrees
from gpiozero import AngularServo
from gpiozero.pins.pigpio import PiGPIOFactory
from time import sleep

servo = AngularServo(
    18,                      # GPIO 18 (physical pin 12)
    min_angle=0,
    max_angle=180,
    pin_factory=PiGPIOFactory(),
    min_pulse_width=0.0005,
    max_pulse_width=0.0025,
)

for angle in (0, 90, 0):
    print("Moving to", angle, "degrees")
    servo.angle = angle
    sleep(1.5)

print("Done")
