// Small client for our broker's WebSocket protocol.
// Publishers and subscribers in the browser both use this class.
// It reconnects by itself and subscribes again after a reconnect.

const listeners = new Set();   // for the connection summary in the header
export const allClients = [];

export class PubSubClient {
  constructor(name, role) {
    this.name = name;
    this.role = role;             // "publisher" | "subscriber" | "both"
    this.filters = new Set();
    this.handlers = {};           // type -> [fn]
    this.status = "connecting";
    this.retry = 1000;
    this.closedByUser = false;
    allClients.push(this);
    this.connect();
  }

  url() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    return `${proto}://${location.host}/ws`;
  }

  connect() {
    this.ws = new WebSocket(this.url());
    this.ws.onopen = () => {
      this.retry = 1000;
      this.raw({ type: "hello", name: this.name, role: this.role });
      for (const f of this.filters) this.raw({ type: "subscribe", filter: f });
      this.setStatus("up");
      clearInterval(this.pinger);
      this.pinger = setInterval(() => this.raw({ type: "ping" }), 25000);   // keep the connection alive
    };
    this.ws.onmessage = (event) => {
      const frame = JSON.parse(event.data);
      this.emit(frame.type, frame);
      this.emit("*", frame);
    };
    this.ws.onclose = () => {
      clearInterval(this.pinger);
      this.setStatus("down");
      if (this.closedByUser) return;
      setTimeout(() => this.connect(), this.retry);
      this.retry = Math.min(this.retry * 2, 10000);   // wait longer each time, max 10 s
    };
  }

  raw(frame) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(frame));
      return true;
    }
    return false;
  }

  publish(topic, payload) {
    return this.raw({ type: "publish", topic, payload });
  }

  subscribe(filter) {
    this.filters.add(filter);
    return this.raw({ type: "subscribe", filter });
  }

  unsubscribe(filter) {
    this.filters.delete(filter);
    return this.raw({ type: "unsubscribe", filter });
  }

  close() {
    this.closedByUser = true;
    const i = allClients.indexOf(this);
    if (i >= 0) allClients.splice(i, 1);
    this.ws.close();
    notify();
  }

  on(type, fn) {
    (this.handlers[type] ||= []).push(fn);
    return this;
  }

  emit(type, frame) {
    for (const fn of this.handlers[type] || []) fn(frame);
  }

  setStatus(s) {
    this.status = s;
    notify();
  }
}

export function onClientsChange(fn) { listeners.add(fn); }
function notify() { for (const fn of listeners) fn(allClients); }

// Same matching rule as the broker (app/broker/topics.py), used by the
// dashboard to show which of its filters matched a message.
export function matches(filter, topic) {
  const f = filter.split("/"), t = topic.split("/");
  for (let i = 0; i < f.length; i++) {
    if (f[i] === "#") return true;
    if (i >= t.length) return false;
    if (f[i] !== "+" && f[i] !== t[i]) return false;
  }
  return f.length === t.length;
}
