import { el, note, statusDot, table, COLOURS } from "./dom.js";

export const HEALTH_STATUSES = Object.freeze(Object.values(COLOURS));
const AGENTS_LABEL = "Agents";

// Unexpected values from the server fall back to "unknown".
const safeStatus = (status) => (HEALTH_STATUSES.includes(status) ? status : COLOURS.UNKNOWN);
const dotFor = (item) => statusDot(safeStatus(item.status), safeStatus(item.status));

export function renderStrip(health) {
  const items = [
    ...health.layers.map((l) => ({ title: l.title, status: l.status })),
    { title: AGENTS_LABEL, status: worst(health.agents) },
  ];
  return el("ul", { className: "strip" }, items.map((i) =>
    el("li", {}, [el("strong", { text: i.title }), el("br"), dotFor(i)])));
}

// Agents have no single status: show the least healthy one.
function worst(agents) {
  const order = [COLOURS.DEGRADED, COLOURS.NOT_CONNECTED, COLOURS.UNKNOWN, COLOURS.HEALTHY];
  const found = order.find((s) => agents.some((a) => safeStatus(a.status) === s));
  return found || COLOURS.UNKNOWN;
}

export function renderLayerHealth(layer) {
  const rows = layer.checks.map((c) => [c.name, dotFor(c), c.detail || ""]);
  return el("div", {}, [
    el("h3", { text: "Status" }),
    el("p", {}, [dotFor(layer)]),
    rows.length ? table(["Check", "Status", "Detail"], rows) : note("No checks reported."),
  ]);
}

export function renderAgents(agents) {
  const rows = agents.map((a) => [a.name, dotFor(a), a.detail || ""]);
  return el("div", {}, [el("h3", { text: AGENTS_LABEL }),
    rows.length ? table(["Agent", "Status", "Detail"], rows) : note("No agents reported.")]);
}
