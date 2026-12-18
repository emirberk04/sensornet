"""Rules for sensor telemetry (what a device is allowed to publish).

Topic:    sensors/<location>/<kind>      e.g. sensors/greenhouse/humidity
Payload:  {"device_id": "gh-hum-1", "value": 61.2, "unit": "%"}

The broker itself is general. It does not know about sensors. These rules
are checked before a sensor reading is given to the broker.
"""
import math
import re

from pydantic import BaseModel, Field, field_validator

# kind -> (unit, lowest value, highest value)
KINDS = {
    "temperature": ("°C", -40.0, 85.0),
    "humidity": ("%", 0.0, 100.0),
    "co2": ("ppm", 250.0, 5000.0),
    "light": ("lux", 0.0, 100000.0),
}
TOPIC = re.compile(r"^sensors/([a-z0-9_-]{1,32})/([a-z0-9_-]{1,32})$")


class Reading(BaseModel):
    device_id: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    value: float
    unit: str = Field(min_length=1, max_length=8)

    @field_validator("value")
    @classmethod
    def finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("value must be a real number")
        return round(v, 2)


class TelemetryError(ValueError):
    pass


def check_reading(topic: str, payload: dict) -> dict:
    """Check topic + payload of a sensor reading. Returns the cleaned payload."""
    m = TOPIC.match(topic)
    if not m:
        raise TelemetryError("sensor topics must look like sensors/<location>/<kind>")
    kind = m.group(2)
    if kind not in KINDS:
        raise TelemetryError(f"unknown sensor kind '{kind}', use one of: {', '.join(KINDS)}")
    reading = Reading.model_validate(payload)
    unit, low, high = KINDS[kind]
    if reading.unit != unit:
        raise TelemetryError(f"{kind} must be sent in {unit}, not {reading.unit}")
    if not low <= reading.value <= high:
        raise TelemetryError(f"{kind} value {reading.value} is out of range ({low:g} to {high:g} {unit})")
    return {**reading.model_dump(), "kind": kind, "location": m.group(1)}
