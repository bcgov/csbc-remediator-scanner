// Shared DOM helpers: the only place that builds elements, dots and tables.
export const COLOURS = Object.freeze({
  HEALTHY: "healthy", NOT_CONNECTED: "not_connected", DEGRADED: "degraded", UNKNOWN: "unknown",
});
const NO_VALUE = "-";

export function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  if (props.className) node.className = props.className;
  if (props.text !== undefined) node.textContent = props.text;
  if (props.attrs) Object.entries(props.attrs).forEach(([k, v]) => node.setAttribute(k, v));
  node.append(...children);
  return node;
}

export const humanize = (word) => String(word).replaceAll("_", " ");

// A coloured dot plus the status word, so colour is never the only signal.
export function statusDot(colour, label) {
  const dot = el("span", { className: `dot dot-${colour}`, attrs: { "aria-hidden": "true" } });
  return el("span", { className: "status" }, [dot, el("span", { text: humanize(label) })]);
}

export const note = (text) => el("p", { className: "note", text });

export const orDash = (value) => (value === null || value === undefined || value === "" ? NO_VALUE : String(value));

// rows: arrays of strings or nodes, one entry per header.
export function table(headers, rows) {
  const head = el("tr", {}, headers.map((h) => el("th", { text: h })));
  const body = rows.map((cells) => el("tr", {}, cells.map((c) =>
    el("td", typeof c === "object" ? {} : { text: c }, typeof c === "object" ? [c] : []))));
  return el("div", { className: "table-box" }, [el("table", {}, [head, ...body])]);
}
