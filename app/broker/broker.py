"""The broker: the middle part of the publish-subscribe pattern.

Publishers send a message to a topic. They do not know who will get it.
Subscribers register a topic filter. They do not know who sends.
Only the broker knows both sides and copies each message to every
subscriber whose filter matches the topic.

Every client has its own outgoing queue. The broker only puts the message
into the queues, so a slow subscriber never blocks the publisher or the
other subscribers.
"""
import asyncio
import itertools
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.broker.topics import check_filter, check_topic, matches

QUEUE_SIZE = 200          # messages waiting for one client
MAX_FILTERS = 20          # subscriptions per client


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass
class Client:
    id: str
    name: str
    role: str                      # publisher, subscriber or both
    internal: bool = False         # True for subscribers that run inside the server
    filters: set = field(default_factory=set)
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(QUEUE_SIZE))
    connected_at: str = field(default_factory=now_iso)
    published: int = 0
    received: int = 0
    dropped: int = 0

    def send(self, frame: dict) -> None:
        """Put a frame in this client's queue. If the queue is full the oldest
        frame is dropped, so one stuck client can not use all the memory."""
        if self.queue.full():
            self.queue.get_nowait()
            self.dropped += 1
        self.queue.put_nowait(frame)


class Broker:
    def __init__(self, retain: bool = True):
        self.clients: dict[str, Client] = {}
        self.subscriptions: dict[str, set[str]] = {}   # filter -> client ids
        self.retained: dict[str, dict] = {}            # topic -> last message
        self.retain = retain
        self.flow = deque(maxlen=40)                   # last deliveries, for the UI
        self.total_published = 0
        self.total_delivered = 0
        self._ids = itertools.count(1)
        self._seq = itertools.count(1)

    # ---------- clients ----------
    def add_client(self, name: str = "client", role: str = "unknown", internal: bool = False) -> Client:
        client = Client(id=f"c{next(self._ids)}", name=name, role=role, internal=internal)
        self.clients[client.id] = client
        return client

    def rename_client(self, client_id: str, name: str, role: str) -> None:
        client = self.clients[client_id]
        client.name, client.role = name, role

    def remove_client(self, client_id: str) -> None:
        client = self.clients.pop(client_id, None)
        if client is None:
            return
        for topic_filter in list(client.filters):
            self._drop_subscription(client_id, topic_filter)

    # ---------- subscribe ----------
    def subscribe(self, client_id: str, topic_filter: str) -> list[dict]:
        """Register a filter. Returns the retained messages that match it,
        so a new subscriber sees the last value of each sensor at once."""
        check_filter(topic_filter)
        client = self.clients[client_id]
        if topic_filter not in client.filters and len(client.filters) >= MAX_FILTERS:
            raise ValueError(f"a client can have at most {MAX_FILTERS} subscriptions")
        client.filters.add(topic_filter)
        self.subscriptions.setdefault(topic_filter, set()).add(client_id)
        return [m for t, m in sorted(self.retained.items()) if matches(topic_filter, t)]

    def unsubscribe(self, client_id: str, topic_filter: str) -> bool:
        client = self.clients[client_id]
        if topic_filter not in client.filters:
            return False
        self._drop_subscription(client_id, topic_filter)
        return True

    def _drop_subscription(self, client_id: str, topic_filter: str) -> None:
        client = self.clients.get(client_id)
        if client is not None:
            client.filters.discard(topic_filter)
        ids = self.subscriptions.get(topic_filter)
        if ids is not None:
            ids.discard(client_id)
            if not ids:
                del self.subscriptions[topic_filter]

    # ---------- publish ----------
    def publish(self, sender_id: str, topic: str, payload: dict) -> int:
        """Copy the message to every matching subscriber. Returns how many
        subscribers got it. The publisher does not wait for them."""
        check_topic(topic)
        sender = self.clients.get(sender_id)
        message = {
            "type": "message",
            "seq": next(self._seq),
            "topic": topic,
            "payload": payload,
            "publisher": sender.name if sender else "unknown",
            "time": now_iso(),
        }
        receivers = self.subscribers_for(topic)
        for client_id in receivers:
            client = self.clients[client_id]
            client.send(message)
            client.received += 1
        if sender:
            sender.published += 1
        if self.retain:
            self.retained[topic] = message
        self.total_published += 1
        self.total_delivered += len(receivers)
        self.flow.appendleft({
            "seq": message["seq"], "time": message["time"], "topic": topic,
            "publisher": message["publisher"],
            "delivered_to": sorted(self.clients[c].name for c in receivers),
        })
        return len(receivers)

    def subscribers_for(self, topic: str) -> set[str]:
        """Ids of clients with at least one matching filter. A client with
        two matching filters still gets the message only once."""
        result = set()
        for topic_filter, ids in self.subscriptions.items():
            if matches(topic_filter, topic):
                result |= ids
        return result

    # ---------- for the broker page ----------
    def snapshot(self) -> dict:
        return {
            "clients": [
                {"id": c.id, "name": c.name, "role": c.role, "internal": c.internal,
                 "filters": sorted(c.filters), "published": c.published,
                 "received": c.received, "dropped": c.dropped, "connected_at": c.connected_at}
                for c in self.clients.values()
            ],
            "subscriptions": {f: sorted(self.clients[i].name for i in ids)
                              for f, ids in sorted(self.subscriptions.items())},
            "topics": [{"topic": t, "value": m["payload"].get("value"), "unit": m["payload"].get("unit"),
                        "publisher": m["publisher"], "time": m["time"]}
                       for t, m in sorted(self.retained.items())],
            "flow": list(self.flow),
            "totals": {"published": self.total_published, "delivered": self.total_delivered,
                       "clients": len(self.clients), "topics": len(self.retained)},
        }
