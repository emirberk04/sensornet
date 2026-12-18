"""History service: a subscriber that runs inside the server.

It subscribes to sensors/# like any other subscriber and keeps the last
readings of every topic in memory. The REST endpoint /api/history lets the
dashboard draw a chart when it opens, before new messages arrive.
"""
import asyncio
from collections import deque

from fastapi import APIRouter, HTTPException, Query, Request

from app.broker.topics import TopicError, check_topic

HISTORY_SIZE = 60

router = APIRouter()


class HistorySubscriber:
    def __init__(self, broker, topic_filter: str = "sensors/#", size: int = HISTORY_SIZE):
        self.broker = broker
        self.topic_filter = topic_filter
        self.size = size
        self.data: dict[str, deque] = {}
        self.client = broker.add_client("history-service", "subscriber", internal=True)
        broker.subscribe(self.client.id, topic_filter)

    def handle(self, message: dict) -> None:
        if message.get("type") != "message":
            return
        points = self.data.setdefault(message["topic"], deque(maxlen=self.size))
        points.append({"time": message["time"], "value": message["payload"]["value"],
                       "device_id": message["payload"]["device_id"]})

    async def run(self) -> None:
        """Take messages from this subscriber's queue for ever."""
        while True:
            message = await self.client.queue.get()
            self.handle(message)

    def get(self, topic: str) -> list:
        return list(self.data.get(topic, []))


@router.get("/api/history")
def history(request: Request, topic: str = Query(..., max_length=120)):
    try:
        check_topic(topic)
    except TopicError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    service = request.app.state.history
    if topic not in service.data:
        raise HTTPException(status_code=404, detail=f"no readings yet for {topic}")
    return {"topic": topic, "points": service.get(topic)}


@router.get("/api/history/topics")
def history_topics(request: Request):
    service = request.app.state.history
    return [{"topic": t, "count": len(p), "last": p[-1] if p else None}
            for t, p in sorted(service.data.items())]
