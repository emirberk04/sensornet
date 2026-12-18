import pytest
from pydantic import ValidationError

from app.publishers.telemetry import TelemetryError, check_reading


def test_good_reading_is_cleaned():
    out = check_reading("sensors/lab/temperature", {"device_id": "t1", "value": 21.456, "unit": "°C"})
    assert out == {"device_id": "t1", "value": 21.46, "unit": "°C", "kind": "temperature", "location": "lab"}


@pytest.mark.parametrize("topic, payload, problem", [
    ("lab/temperature", {"device_id": "t1", "value": 1, "unit": "°C"}, "sensors/<location>/<kind>"),
    ("sensors/lab/pressure", {"device_id": "t1", "value": 1, "unit": "hPa"}, "unknown sensor kind"),
    ("sensors/lab/humidity", {"device_id": "h1", "value": 140, "unit": "%"}, "out of range"),
    ("sensors/lab/temperature", {"device_id": "t1", "value": 20, "unit": "F"}, "must be sent in"),
])
def test_bad_readings(topic, payload, problem):
    with pytest.raises(TelemetryError, match=problem):
        check_reading(topic, payload)


@pytest.mark.parametrize("payload", [
    {"device_id": "t1", "value": "hot", "unit": "°C"},
    {"value": 20, "unit": "°C"},
    {"device_id": "bad id!", "value": 20, "unit": "°C"},
])
def test_bad_payload_shape(payload):
    with pytest.raises(ValidationError):
        check_reading("sensors/lab/temperature", payload)
