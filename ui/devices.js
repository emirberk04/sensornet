// Devices page: simulated sensors. Every device is a PUBLISHER with its own
// WebSocket connection. It only knows the topic it publishes to.
import { PubSubClient } from "./pubsub.js";
import { $, esc, errorText, loadKinds, toast } from "./util.js";

// how a simulated value moves for each kind: start, step, low, high, spike
const SIM = {
  temperature: { start: 22, step: 0.4, low: 17, high: 29, spike: 41 },
  humidity: { start: 55, step: 1.2, low: 35, high: 75, spike: 93 },
  co2: { start: 650, step: 25, low: 420, high: 1100, spike: 1900 },
  light: { start: 420, step: 30, low: 150, high: 900, spike: 2500 },
};

const DEFAULT_DEVICES = [
  ["lab-temp-1", "lab", "temperature"],
  ["lab-hum-1", "lab", "humidity"],
  ["gh-temp-1", "greenhouse", "temperature"],
  ["gh-hum-1", "greenhouse", "humidity"],
  ["office-co2-1", "office", "co2"],
];

const devices = new Map();
let kinds = [];

class Device {
  constructor(id, location, kind, interval = 2) {
    Object.assign(this, { id, location, kind, interval, running: false, timer: null,
      lastValue: null, delivered: null, error: "" });
    this.topic = `sensors/${location}/${kind}`;
    this.sim = SIM[kind];
    this.value = this.sim.start + (Math.random() - 0.5) * this.sim.step * 4;
    this.unit = kinds.find((k) => k.kind === kind)?.unit || "";
    this.client = new PubSubClient(id, "publisher");
    this.client.on("ack", (f) => {
      if (f.for !== "publish") return;
      this.lastValue = f.value;
      this.delivered = f.delivered;
      this.error = "";
      renderRow(this);
    });
    this.client.on("error", (f) => {
      this.error = errorText(f);
      toast(`${this.id}: ${this.error}`, true);
      renderRow(this);
    });
  }

  nextValue() {
    const s = this.sim;
    this.value += (Math.random() - 0.5) * 2 * s.step;
    this.value = Math.min(s.high, Math.max(s.low, this.value));
    return Math.round(this.value * 10) / 10;
  }

  send(value, unit = this.unit) {
    // the publisher only says WHAT and WHERE (topic), never WHO should get it
    const ok = this.client.publish(this.topic, { device_id: this.id, value, unit });
    if (!ok) toast(`${this.id}: not connected to the broker yet`, true);
    return ok;
  }

  start() {
    if (this.running) return;
    this.running = true;
    this.send(this.nextValue());
    this.timer = setInterval(() => this.send(this.nextValue()), this.interval * 1000);
    renderRow(this);
  }

  stop() {
    this.running = false;
    clearInterval(this.timer);
    renderRow(this);
  }

  remove() {
    this.stop();
    this.client.close();
  }
}

function addDevice(id, location, kind, interval) {
  const d = new Device(id, location, kind, interval);
  devices.set(id, d);
  renderTable();
  return d;
}

// ---------- rendering ----------
function renderTable() {
  const body = $("#device-table tbody");
  body.innerHTML = "";
  for (const d of devices.values()) {
    const tr = document.createElement("tr");
    tr.id = `dev-${d.id}`;
    body.append(tr);
    renderRow(d);
  }
  $("#no-devices").hidden = devices.size > 0;
  const select = $("#manual [name=device]");
  select.innerHTML = [...devices.values()].map((d) => `<option value="${esc(d.id)}">${esc(d.id)} (${esc(d.kind)})</option>`).join("");
  fillManualUnit();
}

function renderRow(d) {
  const tr = document.getElementById(`dev-${d.id}`);
  if (!tr) return;
  const value = d.lastValue === null ? "–" : `${d.lastValue} ${esc(d.unit)}`;
  const delivered = d.delivered === null ? "–" : `${d.delivered} subscriber${d.delivered === 1 ? "" : "s"}`;
  tr.innerHTML = `
    <td><span class="dot ${d.running ? "on" : ""}"></span><b>${esc(d.id)}</b><br><span class="hint">every ${d.interval}s</span></td>
    <td><span class="topic">${esc(d.topic)}</span>${d.error ? `<br><span class="form-error">${esc(d.error)}</span>` : ""}</td>
    <td class="num">${value}</td>
    <td class="num">${delivered}</td>
    <td class="btns">
      <button class="small" data-act="${d.running ? "stop" : "start"}">${d.running ? "Stop" : "Start"}</button>
      <button class="small warn" data-act="spike" title="Send one very high value">Spike</button>
      <button class="small danger" data-act="remove" title="Remove device">×</button>
    </td>`;
}

function fillManualUnit() {
  const d = devices.get($("#manual [name=device]").value);
  $("#manual [name=unit]").value = d ? d.unit : "";
}

// ---------- events ----------
function bind() {
  $("#device-table").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-act]");
    if (!btn) return;
    const d = devices.get(btn.closest("tr").id.slice(4));
    const act = btn.dataset.act;
    if (act === "start") d.start();
    if (act === "stop") d.stop();
    if (act === "spike") d.send(d.sim.spike);
    if (act === "remove") { d.remove(); devices.delete(d.id); renderTable(); }
  });

  $("#start-all").onclick = () => devices.forEach((d) => d.start());
  $("#stop-all").onclick = () => devices.forEach((d) => d.stop());

  $("#add-device").addEventListener("submit", (e) => {
    e.preventDefault();
    const form = e.target;
    const err = $(".form-error", form);
    const id = form.device_id.value.trim();
    const location = form.location.value.trim().toLowerCase();
    if (!/^[A-Za-z0-9_.-]{1,40}$/.test(id)) return (err.textContent = "Device id: letters, numbers, _ . - only (max 40).");
    if (devices.has(id)) return (err.textContent = `A device called ${id} already exists.`);
    if (!/^[a-z0-9_-]{1,32}$/.test(location)) return (err.textContent = "Location: a-z, 0-9, _ or - only (max 32).");
    err.textContent = "";
    addDevice(id, location, form.kind.value, Number(form.interval.value));
    form.device_id.value = "";
    toast(`Added ${id}, it will publish to sensors/${location}/${form.kind.value}`);
  });

  $("#manual [name=device]").addEventListener("change", fillManualUnit);
  $("#manual").addEventListener("submit", (e) => {
    e.preventDefault();
    const form = e.target;
    const err = $(".form-error", form), ok = $(".form-ok", form);
    err.textContent = ok.textContent = "";
    const d = devices.get(form.device.value);
    if (!d) return (err.textContent = "Add a device first.");
    if (form.value.value.trim() === "") return (err.textContent = "Write a value.");
    // the value is sent as typed: the broker checks it, so a wrong value shows its error
    const n = Number(form.value.value.replace(",", "."));
    const value = Number.isNaN(n) ? form.value.value : n;
    const once = (f) => {
      if (f.type === "ack" && f.for === "publish") ok.textContent = `Accepted, delivered to ${f.delivered} subscriber(s).`;
      if (f.type === "error") err.textContent = `Broker said: ${errorText(f)}`;
      if (f.type === "ack" || f.type === "error") d.client.handlers["*"] = d.client.handlers["*"].filter((x) => x !== once);
    };
    d.client.on("*", once);
    d.send(value, form.unit.value.trim());
  });
}

export async function initDevices() {
  kinds = await loadKinds();
  const options = kinds.map((k) => `<option value="${k.kind}">${k.kind} (${k.unit})</option>`).join("");
  $("#add-device [name=kind]").innerHTML = options;
  bind();
  for (const [id, loc, kind] of DEFAULT_DEVICES) addDevice(id, loc, kind, 2);
}
