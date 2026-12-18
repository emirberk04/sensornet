// Alerts page: a second SUBSCRIBER, completely separate from the dashboard.
// It subscribes only to the kinds that its rules need (sensors/+/<kind>).
import { PubSubClient } from "./pubsub.js";
import { $, clock, esc, errorText, loadKinds, toast } from "./util.js";

let client;
let rules = [
  { kind: "temperature", op: ">", limit: 35 },
  { kind: "humidity", op: ">", limit: 85 },
  { kind: "co2", op: ">", limit: 1500 },
];
let units = {};
let count = 0;

function filterFor(kind) { return `sensors/+/${kind}`; }

function syncSubscriptions() {
  const wanted = new Set(rules.map((r) => filterFor(r.kind)));
  for (const f of [...client.filters]) if (!wanted.has(f)) client.unsubscribe(f);
  for (const f of wanted) if (!client.filters.has(f)) client.subscribe(f);
  $("#alert-filters").innerHTML = [...client.filters].map((f) => `<span class="chip plain">${esc(f)}</span>`).join("")
    || `<span class="hint">No rules, so no subscriptions.</span>`;
}

function check(m) {
  if (m.retained) return;              // old values are not new alerts
  const p = m.payload;
  for (const r of rules) {
    if (r.kind !== p.kind) continue;
    const broken = r.op === ">" ? p.value > r.limit : p.value < r.limit;
    if (broken) addAlert(m, r);
  }
}

function addAlert(m, r) {
  count += 1;
  const li = document.createElement("li");
  li.innerHTML = `<span class="t">${clock(m.time)}</span>
    <span><b>${esc(m.payload.location)}</b> ${esc(m.payload.kind)} from ${esc(m.payload.device_id)}<br>
    <span class="hint">rule: ${esc(r.kind)} ${r.op === ">" ? "above" : "below"} ${r.limit} ${esc(units[r.kind] || "")}</span></span>
    <span class="v">${m.payload.value} ${esc(m.payload.unit)}</span>`;
  const feed = $("#alert-feed");
  feed.prepend(li);
  while (feed.children.length > 30) feed.lastChild.remove();
  $("#no-alerts").hidden = true;
  const badge = $("#alert-badge");
  badge.textContent = count;
  badge.hidden = false;
  if (location.hash !== "#/alerts") toast(`Alert: ${m.payload.location} ${m.payload.kind} ${m.payload.value} ${m.payload.unit}`);
}

function renderRules() {
  $("#rules").innerHTML = rules.map((r, i) =>
    `<li><span>${esc(r.kind)} ${r.op === ">" ? "above" : "below"} <b>${r.limit}</b> ${esc(units[r.kind] || "")}</span>
     <button type="button" class="small danger" data-i="${i}" title="Remove rule">×</button></li>`).join("")
    || `<li class="hint">No rules yet.</li>`;
}

function bind() {
  $("#rules").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-i]");
    if (!b) return;
    rules.splice(Number(b.dataset.i), 1);
    renderRules();
    syncSubscriptions();
  });
  $("#rule-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const form = e.target, err = $(".form-error", form);
    const limit = Number(form.limit.value.replace(",", "."));
    if (form.limit.value.trim() === "" || Number.isNaN(limit)) return (err.textContent = "Limit must be a number.");
    err.textContent = "";
    rules.push({ kind: form.kind.value, op: form.op.value, limit });
    form.limit.value = "";
    renderRules();
    syncSubscriptions();
  });
  $("#clear-alerts").onclick = () => {
    $("#alert-feed").innerHTML = "";
    count = 0;
    $("#alert-badge").hidden = true;
    $("#no-alerts").hidden = false;
  };
}

export async function initAlerts() {
  const kinds = await loadKinds();
  units = Object.fromEntries(kinds.map((k) => [k.kind, k.unit]));
  $("#rule-form [name=kind]").innerHTML = kinds.map((k) => `<option value="${k.kind}">${k.kind}</option>`).join("");
  client = new PubSubClient("alert-panel", "subscriber");
  client.on("message", check);
  client.on("error", (f) => toast(`Alerts: ${errorText(f)}`, true));
  bind();
  renderRules();
  syncSubscriptions();
}
