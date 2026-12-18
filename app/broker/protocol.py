"""Messages (frames) that a client can send to the broker over the WebSocket.

Every frame is a JSON object with a "type" field:
  {"type": "hello", "name": "lab-sensor-1", "role": "publisher"}
  {"type": "subscribe", "filter": "sensors/+/temperature"}
  {"type": "unsubscribe", "filter": "sensors/+/temperature"}
  {"type": "publish", "topic": "sensors/lab/temperature", "payload": {...}}
  {"type": "ping"}
Pydantic checks the shape of the frame. Anything else gets an error frame back.
"""
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter


class Ping(BaseModel):
    """Keep-alive. Some proxies close a WebSocket that is silent for minutes."""
    type: Literal["ping"]


class Hello(BaseModel):
    type: Literal["hello"]
    name: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9 _.-]+$")
    role: Literal["publisher", "subscriber", "both"]


class Subscribe(BaseModel):
    type: Literal["subscribe"]
    filter: str = Field(min_length=1, max_length=120)


class Unsubscribe(BaseModel):
    type: Literal["unsubscribe"]
    filter: str = Field(min_length=1, max_length=120)


class Publish(BaseModel):
    type: Literal["publish"]
    topic: str = Field(min_length=1, max_length=120)
    payload: dict


Frame = Annotated[Union[Ping, Hello, Subscribe, Unsubscribe, Publish], Field(discriminator="type")]
frame_adapter = TypeAdapter(Frame)

MAX_FRAME_BYTES = 4096


def error(message: str, details: list | None = None) -> dict:
    frame = {"type": "error", "error": message}
    if details:
        frame["details"] = details
    return frame


def short_details(exc) -> list:
    """Turn a pydantic ValidationError into a short list for the client."""
    out = []
    for e in exc.errors():
        place = ".".join(str(p) for p in e["loc"] if not str(p).startswith(("Ping", "Hello", "Subscribe", "Unsubscribe", "Publish")))
        out.append({"field": place or "frame", "problem": e["msg"]})
    return out
