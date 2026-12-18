// Broker page: shows what is inside the broker (read from GET /api/broker).
// This page is not a publisher or subscriber; it only looks at the broker.
import { $, clock, esc } from "./util.js";

let timer;

async function refresh() {
  try {
    const r = await fetch("/api/broker");
    if (!r.ok) throw new Error(r.status);
    render(await r.json());
  } catch {
    $("#totals").innerHTML = `<div class="stat"><b>–</b><span>broker not reachable</span></div>`;
  }
}

function render(s) {
  const t = s.totals;
  $("#totals").innerHTML = [
    [t.clients, "clients"], [t.topics, "topics"], [t.published, "published"], [t.delivered, "delivered"],
  ].map(([n, label]) => `<div class="stat"><b>${n}</b><span>${label}</span></div>`).join("");

  $("#flow").innerHTML = s.flow.map((f) => `
    <li><span class="seq">#${f.seq}</span><span class="hint">${clock(f.time)}</span>
      <span><b>${esc(f.publisher)}</b> <span class="arrow">→</span></span>
      <span class="topic">${esc(f.topic)}</span>
      <span class="to">${f.delivered_to.length
        ? f.delivered_to.map((n) => `<span class="chip plain">${esc(n)}</span>`).join("")
        : `<span class="none">no subscriber for this topic</span>`}</span></li>`).join("")
    || `<li class="empty">Nothing published yet.</li>`;

  $("#subs-table tbody").innerHTML = Object.entries(s.subscriptions).map(([f, names]) =>
    `<tr><td><code>${esc(f)}</code></td><td>${names.map(esc).join(", ")}</td></tr>`).join("")
    || `<tr><td colspan="2" class="empty">No subscriptions.</td></tr>`;

  $("#topics-table tbody").innerHTML = s.topics.map((x) =>
    `<tr><td class="topic">${esc(x.topic)}</td><td class="num">${x.value} ${esc(x.unit)}</td><td>${esc(x.publisher)}</td></tr>`).join("")
    || `<tr><td colspan="3" class="empty">No topics yet.</td></tr>`;

  $("#clients-table tbody").innerHTML = s.clients.map((c) =>
    `<tr><td><b>${esc(c.name)}</b> <span class="hint">${c.id}${c.internal ? " · inside server" : ""}</span></td>
     <td>${esc(c.role)}</td><td>${c.filters.map((f) => `<code>${esc(f)}</code>`).join(" ") || "–"}</td>
     <td class="num">${c.published}</td><td class="num">${c.received}</td></tr>`).join("");
}

export function startBrokerView() { refresh(); clearInterval(timer); timer = setInterval(refresh, 1500); }
export function stopBrokerView() { clearInterval(timer); }
