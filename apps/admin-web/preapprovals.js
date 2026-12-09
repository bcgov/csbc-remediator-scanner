import { el, note, statusDot, table, orDash, COLOURS } from "./dom.js";
import { post, ENDPOINTS } from "./api.js";
import { signoff } from "./form.js";
import { renderNewPreapproval } from "./preapproval-form.js";

const STATUS_COLOUR = Object.freeze({
  active: COLOURS.HEALTHY,
  expired: COLOURS.DEGRADED,
  revoked: COLOURS.NOT_CONNECTED,
  invalid: COLOURS.UNKNOWN,
});
const ACTIVE = "active";
const NOT_SET_UP = "No pre-approvals file yet (not set up)";
const HEADERS = ["Id", "Tool", "Approver", "Issued", "Valid days", "Expires", "Status", "Action"];
const ACK_TEXT = "I approve this exact tool and scope. It stays in the admin audit log and " +
  "the governance change log must record it.";

export function renderPreapprovals(data, apps, onDone) {
  const sign = signoff({ key: "preapprovals", ackText: ACK_TEXT, onDone });
  const revoke = (id) => sign.bind(el("button", { text: "Revoke", attrs: { type: "button" } }),
    (name) => post(ENDPOINTS.PREAPPROVALS, { action: "revoke", name, confirm: true, id }));
  const rows = data.entries.map((e) => [
    e.id, e.tool, e.approver, orDash(e.issued_at), orDash(e.valid_days), orDash(e.expires_at),
    statusDot(STATUS_COLOUR[e.status] || COLOURS.UNKNOWN, e.status),
    e.status === ACTIVE ? revoke(e.id) : "",
  ]);
  const body = !data.file_present ? note(NOT_SET_UP)
    : rows.length ? table(HEADERS, rows) : note("The pre-approvals file has no entries.");
  return el("div", {}, [el("h3", { text: "Pre-approvals" }), body, renderNewPreapproval(apps, sign)]);
}
