// Page shell: hash routing between the four pages and the connection summary.
import { initDevices } from "./devices.js";
import { initDashboard } from "./dashboard.js";
import { initAlerts } from "./alerts.js";
import { startBrokerView, stopBrokerView } from "./broker.js";
import { onClientsChange } from "./pubsub.js";
import { $, $$ } from "./util.js";

const PAGES = ["devices", "broker", "dashboard", "alerts"];

function route() {
  const page = (location.hash.match(/^#\/(\w+)/) || [])[1];
  const current = PAGES.includes(page) ? page : "devices";
  for (const p of PAGES) $(`#page-${p}`).classList.toggle("on", p === current);
  $$("nav a").forEach((a) => a.classList.toggle("on", a.dataset.page === current));
  if (current === "broker") startBrokerView(); else stopBrokerView();
  window.scrollTo(0, 0);
}

onClientsChange((clients) => {
  const up = clients.filter((c) => c.status === "up").length;
  const down = clients.length - up;
  $("#conn-summary").innerHTML = `<span class="up">${up} connected</span>` + (down ? `<span class="down">${down} reconnecting</span>` : "");
});

window.addEventListener("hashchange", route);
route();
initDevices();
initDashboard();
initAlerts();
