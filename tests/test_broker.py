import pytest

from app.broker.broker import Broker, MAX_FILTERS

READING = {"device_id": "d1", "value": 21.5, "unit": "°C"}


def setup():
    b = Broker()
    pub = b.add_client("sensor", "publisher")
    a = b.add_client("dash", "subscriber")
    c = b.add_client("alerts", "subscriber")
    return b, pub, a, c


def test_message_goes_only_to_matching_subscribers():
    b, pub, a, c = setup()
    b.subscribe(a.id, "sensors/#")
    b.subscribe(c.id, "sensors/+/humidity")
    delivered = b.publish(pub.id, "sensors/lab/temperature", READING)
    assert delivered == 1
    assert a.queue.qsize() == 1 and c.queue.qsize() == 0
    msg = a.queue.get_nowait()
    assert msg["topic"] == "sensors/lab/temperature" and msg["publisher"] == "sensor"


def test_publisher_does_not_need_subscribers():
    b, pub, a, c = setup()
    assert b.publish(pub.id, "sensors/lab/temperature", READING) == 0
    assert b.flow[0]["delivered_to"] == []


def test_two_matching_filters_deliver_once():
    b, pub, a, c = setup()
    b.subscribe(a.id, "sensors/#")
    b.subscribe(a.id, "sensors/lab/#")
    b.publish(pub.id, "sensors/lab/temperature", READING)
    assert a.queue.qsize() == 1


def test_unsubscribe_stops_messages():
    b, pub, a, c = setup()
    b.subscribe(a.id, "sensors/#")
    assert b.unsubscribe(a.id, "sensors/#") is True
    b.publish(pub.id, "sensors/lab/temperature", READING)
    assert a.queue.qsize() == 0
    assert b.unsubscribe(a.id, "sensors/#") is False


def test_new_subscriber_gets_retained_last_value():
    b, pub, a, c = setup()
    b.publish(pub.id, "sensors/lab/temperature", READING)
    b.publish(pub.id, "sensors/lab/temperature", {**READING, "value": 22.0})
    retained = b.subscribe(a.id, "sensors/+/temperature")
    assert [m["payload"]["value"] for m in retained] == [22.0]


def test_removed_client_loses_subscriptions():
    b, pub, a, c = setup()
    b.subscribe(a.id, "sensors/#")
    b.remove_client(a.id)
    assert "sensors/#" not in b.subscriptions
    assert b.publish(pub.id, "sensors/lab/temperature", READING) == 0


def test_full_queue_drops_oldest_not_blocks():
    b, pub, a, c = setup()
    b.subscribe(a.id, "sensors/#")
    for i in range(a.queue.maxsize + 5):
        b.publish(pub.id, "sensors/lab/temperature", {**READING, "value": float(i)})
    assert a.queue.qsize() == a.queue.maxsize
    assert a.dropped == 5


def test_subscription_limit():
    b, pub, a, c = setup()
    for i in range(MAX_FILTERS):
        b.subscribe(a.id, f"sensors/room{i}/#")
    with pytest.raises(ValueError):
        b.subscribe(a.id, "sensors/extra/#")
