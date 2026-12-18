// Dashboard page: a SUBSCRIBER. It never talks to the devices. It only tells
// the broker which topic filters it wants and draws what the broker sends.
import { PubSubClient, matches } from "./pubsub.js";
import { $, ago, clock, esc, errorText, toast } from "./util.js";

const MAX_POINTS = 40;
const cards = new Map();          // topic -> { el, points: [], last }
let received = 0;
let client;

function connect() {
  client = new PubSubClient(`dashboard-${Math.random().toString(36).slice(2, 6)}`, "subscriber");
  client.on("message", onMessage);
  client.on("ack", (f) => {
    if (f.for === "subscribe") toast(`Subscribed to ${f.filter}` + (f.retained ? ` (${f.retained} last values)` : ""));
  });
  client.on("error", (f) => {
    $("#sub-form .form-error").textContent = errorText(f);
  });
}

async function onMessage(m) {
  let card = cards.get(m.topic);
  if (!card) {
    card = { points: [], el: makeCard(m.topic) };
    cards.set(m.topic, card);
    await loadHistory(m.topic, card);        // fill the chart from the history service
  }
  if (!card.points.length || card.points.at(-1).time !== m.time) {
    card.points.push({ time: m.time, value: m.payload.value });
    if (card.points.length > MAX_POINTS) card.points.shift();
  }
  card.last = m;
  drawCard(card, !m.retained);
  if (!m.retained) addReceived(m);
  $("#no-cards").hidden = cards.size > 0;
}

async function loadHistory(topic, card) {
  try {
    const r = await fetch(`/api/history?topic=${encodeURIComponent(topic)}`);
    if (r.ok) card.points = (await r.json()).points.slice(-MAX_POINTS);
  } catch { /* no history is fine, live data still comes */ }
}

function makeCard(topic) {
  const el = document.createElement("article");
  el.className = "card";
  // keep the cards in topic order
  const after = [...cards.keys()].filter((t) => t < topic).sort().at(-1);
  if (after) cards.get(after).el.after(el);
  else $("#cards").prepend(el);
  return el;
}

function drawCard(card, fresh) {
  const m = card.last, p = m.payload;
  card.el.innerHTML = `
    <div class="where"><span>${esc(p.location)}</span><span>${esc(p.kind)}</span></div>
    <div class="val">${p.value}<small>${esc(p.unit)}</small></div>
    <div class="meta">${esc(p.device_id)} · <span class="topic">${esc(m.topic)}</span></div>
    ${sparkline(card.points)}
    <div class="meta" data-time="${m.time}">${ago(m.time)}</div>`;
  if (fresh) {
    card.el.classList.add("fresh");
    setTimeout(() => card.el.classList.remove("fresh"), 600);
  }
}

function sparkline(points) {
  if (points.length < 2) return `<svg viewBox="0 0 200 42"></svg>`;
  const vals = points.map((p) => p.value);
  const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
  const xy = vals.map((v, i) => `${(i / (vals.length - 1)) * 200},${38 - ((v - lo) / span) * 34}`);
  return `<svg viewBox="0 0 200 42" preserveAspectRatio="none" aria-label="last ${vals.length} values">
    <polyline points="${xy.join(" ")}" fill="none" stroke="#0e7a6b" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}

function addReceived(m) {
  received += 1;
  const matched = [...client.filters].filter((f) => matches(f, m.topic));
  const tr = document.createElement("tr");
  tr.innerHTML = `<td class="num">${m.seq}</td><td class="num">${clock(m.time)}</td>
    <td class="topic">${esc(m.topic)}</td><td class="num">${m.payload.value} ${esc(m.payload.unit)}</td>
    <td>${matched.map((f) => `<span class="chip plain">${esc(f)}</span>`).join(" ")}</td>`;
  const body = $("#received tbody");
  body.prepend(tr);
  while (body.rows.length > 15) body.deleteRow(-1);
}

function renderFilters() {
  $("#my-filters").innerHTML = [...client.filters].map((f) =>
    `<span class="chip">${esc(f)}<button type="button" data-f="${esc(f)}" title="Unsubscribe">×</button></span>`).join("")
    || `<span class="hint">Not subscribed to anything. Nothing will arrive.</span>`;
}

function removeCardsNotMatching() {
  for (const [topic, card] of cards) {
    if (![...client.filters].some((f) => matches(f, topic))) {
      card.el.remove();
      cards.delete(topic);
    }
  }
  $("#no-cards").hidden = cards.size > 0;
}

function bind() {
  const form = $("#sub-form");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const filter = form.filter.value.trim();
    form.querySelector(".form-error").textContent = "";
    if (!filter) return (form.querySelector(".form-error").textContent = "Write a topic filter.");
    if (client.filters.has(filter)) return toast(`Already subscribed to ${filter}`);
    // the broker checks the filter; a wrong one comes back as an error frame
    const once = (f) => {
      if (f.type === "error") { client.filters.delete(filter); renderFilters(); }
      if (f.type === "ack" || f.type === "error") client.handlers["*"] = client.handlers["*"].filter((x) => x !== once);
    };
    client.on("*", once);
    client.subscribe(filter);
    renderFilters();
  });
  $(".presets", form).addEventListener("click", (e) => {
    const b = e.target.closest("button[data-f]");
    if (b) { form.filter.value = b.dataset.f; form.requestSubmit(); }
  });
  $("#my-filters").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-f]");
    if (!b) return;
    client.unsubscribe(b.dataset.f);
    renderFilters();
    removeCardsNotMatching();
  });
  // keep the "x seconds ago" texts fresh
  setInterval(() => document.querySelectorAll("#cards [data-time]").forEach((el) => (el.textContent = ago(el.dataset.time))), 1000);
}

export function initDashboard() {
  connect();
  bind();
  client.subscribe("sensors/#");
  renderFilters();
}
