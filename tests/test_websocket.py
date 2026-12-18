"""End-to-end tests through the real WebSocket endpoint."""


def hello(ws, name, role):
    assert ws.receive_json()["type"] == "welcome"
    ws.send_json({"type": "hello", "name": name, "role": role})
    assert ws.receive_json() == {"type": "ack", "for": "hello", "name": name}


def test_publish_reaches_subscriber(client):
    with client.websocket_connect("/ws") as sub, client.websocket_connect("/ws") as pub:
        hello(sub, "dash", "subscriber")
        hello(pub, "lab-temp-1", "publisher")
        sub.send_json({"type": "subscribe", "filter": "sensors/+/temperature"})
        assert sub.receive_json()["for"] == "subscribe"
        pub.send_json({"type": "publish", "topic": "sensors/lab/temperature",
                       "payload": {"device_id": "lab-temp-1", "value": 23.4, "unit": "°C"}})
        ack = pub.receive_json()
        assert ack["for"] == "publish"
        assert ack["delivered"] == 2          # dash + history-service
        msg = sub.receive_json()
        assert msg["type"] == "message" and msg["payload"]["value"] == 23.4
        assert msg["publisher"] == "lab-temp-1"


def test_not_matching_subscriber_gets_nothing(client):
    with client.websocket_connect("/ws") as sub, client.websocket_connect("/ws") as pub:
        hello(sub, "hum", "subscriber")
        hello(pub, "t", "publisher")
        sub.send_json({"type": "subscribe", "filter": "sensors/+/humidity"})
        sub.receive_json()
        pub.send_json({"type": "publish", "topic": "sensors/lab/temperature",
                       "payload": {"device_id": "t", "value": 20, "unit": "°C"}})
        assert pub.receive_json()["delivered"] == 1
        # only history-service (inside the server, sensors/#) got it, not "hum"
        state = client.get("/api/broker").json()
        assert state["flow"][0]["delivered_to"] == ["history-service"]


def test_error_frames(client):
    with client.websocket_connect("/ws") as ws:
        hello(ws, "tester", "both")
        ws.send_text("not json")
        assert ws.receive_json()["error"] == "frame is not valid JSON"
        ws.send_json({"type": "dance"})
        assert ws.receive_json()["error"] == "invalid frame"
        ws.send_json({"type": "subscribe", "filter": "sensors/#/x"})
        assert "#" in ws.receive_json()["error"]
        ws.send_json({"type": "publish", "topic": "sensors/lab/humidity",
                      "payload": {"device_id": "h", "value": 140, "unit": "%"}})
        assert "out of range" in ws.receive_json()["error"]
        ws.send_json({"type": "unsubscribe", "filter": "sensors/#"})
        assert "not subscribed" in ws.receive_json()["error"]


def test_subscriber_can_not_publish(client):
    with client.websocket_connect("/ws") as ws:
        hello(ws, "only-sub", "subscriber")
        ws.send_json({"type": "publish", "topic": "sensors/lab/temperature",
                      "payload": {"device_id": "x", "value": 20, "unit": "°C"}})
        assert "only a subscriber" in ws.receive_json()["error"]


def test_retained_value_on_subscribe(client):
    with client.websocket_connect("/ws") as pub:
        hello(pub, "p", "publisher")
        pub.send_json({"type": "publish", "topic": "sensors/office/co2",
                       "payload": {"device_id": "c", "value": 800, "unit": "ppm"}})
        pub.receive_json()
    with client.websocket_connect("/ws") as sub:
        hello(sub, "late", "subscriber")
        sub.send_json({"type": "subscribe", "filter": "sensors/office/#"})
        ack = sub.receive_json()
        assert ack["retained"] == 1
        msg = sub.receive_json()
        assert msg["retained"] is True and msg["payload"]["value"] == 800


def test_disconnect_removes_client(client):
    with client.websocket_connect("/ws") as ws:
        hello(ws, "short-lived", "subscriber")
        ws.send_json({"type": "subscribe", "filter": "sensors/#"})
        ws.receive_json()
    names = [c["name"] for c in client.get("/api/broker").json()["clients"]]
    assert "short-lived" not in names


def test_ping(client):
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}
