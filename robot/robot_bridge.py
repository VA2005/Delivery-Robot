import asyncio, json, websockets
from gpiozero import AngularServo
from gpiozero.pins.pigpio import PiGPIOFactory

f = PiGPIOFactory()
SERVOS = {
    1: AngularServo(18, min_angle=0, max_angle=180, pin_factory=f,
                    min_pulse_width=0.0005, max_pulse_width=0.0025),
    2: AngularServo(19, min_angle=0, max_angle=180, pin_factory=f,
                    min_pulse_width=0.0005, max_pulse_width=0.0025),
}
CLOSED, OPEN = 0, 90
for s in SERVOS.values(): s.angle = CLOSED

URL = "ws://IP_SERVER:8000/ws/robot?key=ROBOT_KEY"

async def mo_nap(ngan):
    s = SERVOS.get(ngan)
    if not s: return
    s.angle = OPEN
    await asyncio.sleep(8)
    s.angle = CLOSED

async def main():
    async for ws in websockets.connect(URL):
        try:
            async for raw in ws:
                m = json.loads(raw)
                if m.get("event") == "UNLOCK_COMMAND":
                    asyncio.create_task(mo_nap(m["compartment"]))
        except websockets.ConnectionClosed:
            continue

asyncio.run(main())
