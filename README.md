# Sensor Network – Publish-Subscribe prototype

SENG315 / SENG451 Homework III – Group 7
Ela Soydan, Nourıa Mahamoud Osman, Emir Berk Alan

Sensors (devices) publish telemetry to topics like `sensors/lab/temperature`.
Subscribers (dashboard, alert panel, history service) tell the broker which
topics they want, using filters like `sensors/+/temperature`. The broker is the
only part that knows both sides and copies every message to the matching
subscribers. Publishers and subscribers never talk to each other directly.

## Parts

| Part | Role in the pattern | Where |
|---|---|---|
| Broker | keeps subscriptions, matches topics, delivers messages, keeps the last value (retained) | `app/broker/broker.py`, `app/broker/topics.py` |
| WebSocket endpoint | the connection between clients and broker, checks every frame | `app/broker/ws.py`, `app/broker/protocol.py` |
| Devices | publishers (in the browser and a Python script) | `ui/devices.js`, `sensors/simulator.py`, `app/publishers/telemetry.py` |
| Dashboard | subscriber with filters chosen by the user | `ui/dashboard.js` |
| Alert panel | second subscriber, only kinds used in its rules | `ui/alerts.js` |
| History service | subscriber inside the server, keeps the last 60 values per topic | `app/subscribers/history.py` |
| Broker page | shows subscriptions, topics and every delivery | `ui/broker.js` |

## Topics

`sensors/<location>/<kind>` – kinds: temperature (°C), humidity (%), co2 (ppm), light (lux).
Filters: `+` = one level, `#` = all remaining levels (only at the end).

## Protocol (JSON over WebSocket `/ws`)

```
client -> broker   {"type":"hello","name":"lab-temp-1","role":"publisher"}
client -> broker   {"type":"subscribe","filter":"sensors/+/temperature"}
client -> broker   {"type":"publish","topic":"sensors/lab/temperature",
                    "payload":{"device_id":"lab-temp-1","value":21.4,"unit":"°C"}}
broker -> client   {"type":"message","seq":12,"topic":"...","payload":{...},"publisher":"lab-temp-1","time":"..."}
broker -> client   {"type":"ack","for":"publish","delivered":3}
broker -> client   {"type":"error","error":"humidity value 140.0 is out of range (0 to 100 %)"}
```

REST: `GET /api/broker`, `GET /api/history?topic=...`, `GET /api/kinds`, `GET /health`.

## Run on your computer

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload      # open http://localhost:8000
pytest -q                          # tests
```

Extra publishers from the terminal:

```bash
python -m sensors.simulator --url ws://localhost:8000/ws --location garage --kinds temperature,co2
```

## Deployment

Render free web service (`render.yaml`). Build: `pip install -r requirements.txt`,
start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. The free plan sleeps
after 15 minutes without visits, so the first visit can take about a minute.
