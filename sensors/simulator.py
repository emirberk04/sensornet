"""Command-line sensor simulator: real publishers outside the browser.

It opens one WebSocket connection per device and publishes readings, like
small IoT devices would. Example (local server):

    python -m sensors.simulator --url ws://localhost:8000/ws --location garage

Against the deployed site use wss://<your-app>.onrender.com/ws
"""
import argparse
import asyncio
import json
import random

import websockets

START = {"temperature": (21.0, 0.4, "°C"), "humidity": (50.0, 1.5, "%"),
         "co2": (700.0, 30.0, "ppm"), "light": (400.0, 40.0, "lux")}


async def device(url: str, device_id: str, location: str, kind: str, interval: float, count: int):
    value, step, unit = START[kind]
    topic = f"sensors/{location}/{kind}"
    async with websockets.connect(url) as ws:
        await ws.send(json.dumps({"type": "hello", "name": device_id, "role": "publisher"}))
        sent = 0
        while count == 0 or sent < count:
            value += random.uniform(-step, step)
            await ws.send(json.dumps({"type": "publish", "topic": topic,
                                      "payload": {"device_id": device_id, "value": round(value, 1), "unit": unit}}))
            # read until the answer to our publish (skip welcome / hello ack)
            while True:
                reply = json.loads(await ws.recv())
                if reply["type"] == "error":
                    print(f"{device_id}: broker error: {reply['error']}")
                    break
                if reply["type"] == "ack" and reply.get("for") == "publish":
                    print(f"{device_id} -> {topic} = {reply['value']} {unit}  (delivered to {reply['delivered']})")
                    break
            sent += 1
            await asyncio.sleep(interval)


async def main():
    parser = argparse.ArgumentParser(description="Publish simulated sensor readings to the broker.")
    parser.add_argument("--url", default="ws://localhost:8000/ws")
    parser.add_argument("--location", default="garage")
    parser.add_argument("--kinds", default="temperature,humidity", help="comma separated: temperature,humidity,co2,light")
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--count", type=int, default=0, help="readings per device, 0 = until Ctrl+C")
    args = parser.parse_args()
    kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]
    bad = [k for k in kinds if k not in START]
    if bad:
        parser.error(f"unknown kind(s): {', '.join(bad)}")
    await asyncio.gather(*(device(args.url, f"{args.location}-{k}-py", args.location, k, args.interval, args.count)
                           for k in kinds))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
