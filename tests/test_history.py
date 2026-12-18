import asyncio

from app.broker.broker import Broker
from app.subscribers.history import HistorySubscriber


def test_history_keeps_last_values():
    b = Broker()
    h = HistorySubscriber(b, size=3)
    pub = b.add_client("p", "publisher")
    for v in [1, 2, 3, 4]:
        b.publish(pub.id, "sensors/lab/temperature", {"device_id": "p", "value": v, "unit": "°C"})
    while not h.client.queue.empty():
        h.handle(h.client.queue.get_nowait())
    assert [p["value"] for p in h.get("sensors/lab/temperature")] == [2, 3, 4]


def test_history_api(client):
    with client.websocket_connect("/ws") as pub:
        pub.receive_json()
        pub.send_json({"type": "hello", "name": "p", "role": "publisher"})
        pub.receive_json()
        pub.send_json({"type": "publish", "topic": "sensors/lab/light",
                       "payload": {"device_id": "l1", "value": 300, "unit": "lux"}})
        pub.receive_json()
    # give the history task a moment to read its queue
    for _ in range(20):
        r = client.get("/api/history", params={"topic": "sensors/lab/light"})
        if r.status_code == 200:
            break
        asyncio.run(asyncio.sleep(0.05))
    assert r.status_code == 200 and r.json()["points"][-1]["value"] == 300
    assert client.get("/api/history", params={"topic": "sensors/nowhere/light"}).status_code == 404
    bad = client.get("/api/history", params={"topic": "sensors/#"})
    assert bad.status_code == 400 and "wildcards" in bad.json()["error"]
