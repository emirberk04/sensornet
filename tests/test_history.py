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
