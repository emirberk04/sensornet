"""WebSocket endpoint: how publishers and subscribers talk to the broker.

Each connection is one client. A reader loop takes frames from the client,
checks them and calls the broker. A writer task sends everything that the
broker puts into the client's queue (messages, acks, errors) back to it.
"""
import asyncio
import json

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.broker.protocol import (MAX_FRAME_BYTES, Hello, Ping, Publish, Subscribe, Unsubscribe,
                                 error, frame_adapter, short_details)
from app.broker.topics import TopicError
from app.publishers.telemetry import TelemetryError, check_reading

router = APIRouter()


@router.websocket("/ws")
async def broker_socket(ws: WebSocket):
    broker = ws.app.state.broker
    await ws.accept()
    client = broker.add_client()
    writer = asyncio.create_task(_writer(ws, client))
    client.send({"type": "welcome", "client_id": client.id})
    try:
        while True:
            raw = await ws.receive_text()
            reply = handle_frame(broker, client, raw)
            for frame in reply:
                client.send(frame)
    except WebSocketDisconnect:
        pass
    finally:
        broker.remove_client(client.id)
        writer.cancel()


async def _writer(ws: WebSocket, client) -> None:
    try:
        while True:
            frame = await client.queue.get()
            await ws.send_json(frame)
    except (asyncio.CancelledError, RuntimeError, WebSocketDisconnect):
        pass


def handle_frame(broker, client, raw: str) -> list[dict]:
    """Check one frame and do what it asks. Returns the frames to send back."""
    if len(raw.encode()) > MAX_FRAME_BYTES:
        return [error(f"frame is too big (max {MAX_FRAME_BYTES} bytes)")]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return [error("frame is not valid JSON")]
    try:
        frame = frame_adapter.validate_python(data)
    except ValidationError as exc:
        return [error("invalid frame", short_details(exc))]

    try:
        if isinstance(frame, Ping):
            return [{"type": "pong"}]

        if isinstance(frame, Hello):
            broker.rename_client(client.id, frame.name, frame.role)
            return [{"type": "ack", "for": "hello", "name": frame.name}]

        if isinstance(frame, Subscribe):
            retained = broker.subscribe(client.id, frame.filter)
            return [{"type": "ack", "for": "subscribe", "filter": frame.filter,
                     "retained": len(retained)}] + [{**m, "retained": True} for m in retained]

        if isinstance(frame, Unsubscribe):
            removed = broker.unsubscribe(client.id, frame.filter)
            if not removed:
                return [error(f"not subscribed to {frame.filter}")]
            return [{"type": "ack", "for": "unsubscribe", "filter": frame.filter}]

        if isinstance(frame, Publish):
            if client.role == "subscriber":
                return [error("this client said it is only a subscriber, it can not publish")]
            payload = check_reading(frame.topic, frame.payload)
            delivered = broker.publish(client.id, frame.topic, payload)
            return [{"type": "ack", "for": "publish", "topic": frame.topic,
                     "value": payload["value"], "delivered": delivered}]
    except ValidationError as exc:
        return [error("invalid sensor reading", short_details(exc))]
    except (TopicError, TelemetryError, ValueError) as exc:
        return [error(str(exc))]
    return [error("unknown frame")]


@router.get("/api/broker")
def broker_state(request: Request):
    """What the broker knows right now: clients, subscriptions, topics, last deliveries."""
    return request.app.state.broker.snapshot()
