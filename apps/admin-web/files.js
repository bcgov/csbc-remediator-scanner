import { el, note, statusDot, table, orDash, COLOURS } from "./dom.js";
import { post, ENDPOINTS } from "./api.js";
import { signoff } from "./form.js";

const STATE_COLOUR = Object.freeze({
  accepted: COLOURS.HEALTHY,
  changed: COLOURS.DEGRADED,
  not_accepted: COLOURS.NOT_CONNECTED,
  not_covered: COLOURS.UNKNOWN,
  missing: COLOURS.DEGRADED,
});
const WRITABLE_LAYERS = Object.freeze(["identity", "workflow", "knowledge", "capabilities"]);
const ACCEPTABLE_STATES = Object.freeze(["not_accepted", "changed"]);
const HEADERS = ["Path", "What it is", "State", "Accepted by", "Accepted on"];
const ACTION_HEADER = "Action";
const READ_ONLY_NOTE = "This layer is read-only here: it is not covered by the layer acceptance door.";
const ACK_TEXT = "I accept the current version of these files. It is recorded in the admin audit log.";
const ACCEPT_LAYER = "Accept current versions of this layer";
const ACCEPT_ROW = "Accept";
const REACCEPT_ROW = "Re-accept";

const acceptRequest = (layer, name, path) => post(ENDPOINTS.ACCEPT, { name, confirm: true, layer, ...(path && { path }) });
const button = (text) => el("button", { text, attrs: { type: "button" } });

export function renderFiles(layer, onDone) {
  const layerId = String(layer.id).toLowerCase();
  const writable = WRITABLE_LAYERS.includes(layerId);
  const form = writable && signoff({ key: layerId, ackText: ACK_TEXT, onDone });
  const rowAction = (f) => (f.state === "missing" ? "" : form.bind(
    button(ACCEPTABLE_STATES.includes(f.state) ? ACCEPT_ROW : REACCEPT_ROW),
    (name) => acceptRequest(layerId, name, f.path)));
  const rows = layer.files.map((f) => [
    el("code", { text: f.path }),
    f.note || "",
    statusDot(STATE_COLOUR[f.state] || COLOURS.UNKNOWN, f.state),
    orDash(f.accepted_by),
    orDash(f.accepted_at),
    ...(writable ? [rowAction(f)] : []),
  ]);
  const nodes = [el("h3", { text: "Files in this layer" })];
  if (writable) {
    const accept = form.bind(button(ACCEPT_LAYER), (name) => acceptRequest(layerId, name));
    nodes.push(el("div", { className: "form-box" }, [...form.fields, accept, form.status]));
  }
  nodes.push(rows.length ? table(writable ? [...HEADERS, ACTION_HEADER] : HEADERS, rows)
    : note("No files listed for this layer."));
  if (!writable) nodes.push(note(READ_ONLY_NOTE));
  return el("div", {}, nodes);
}
