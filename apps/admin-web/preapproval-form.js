import { el, note } from "./dom.js";
import { post, ENDPOINTS } from "./api.js";
import { field } from "./form.js";

const TOOLS = Object.freeze(["scan_nmap", "scan_zap", "custom_path"]);
const VALID_DAYS = Object.freeze([7, 14]);
const RADIO_GROUP = "valid_days";
const NO_APPS = "No scannable application is available.";

const option = (value, text) => el("option", { text, attrs: { value } });

function daysChoice(days, checked) {
  const radio = el("input", { attrs: { type: "radio", name: RADIO_GROUP, value: String(days) } });
  radio.checked = checked;
  return el("label", { className: "ack" }, [radio, el("span", { text: `${days} days` })]);
}

export function renderNewPreapproval(apps, sign) {
  const scannable = apps.filter((a) => a.scannable);
  const tool = el("select", {}, TOOLS.map((t) => option(t, t)));
  const app = el("select", {}, scannable.map((a) => option(a.id, a.name || a.id)));
  const days = VALID_DAYS.map((d, i) => daysChoice(d, i === 0));
  const create = (name) => {
    if (!scannable.length) throw new Error(NO_APPS);
    const chosen = days.map((l) => l.firstChild).find((r) => r.checked);
    return post(ENDPOINTS.PREAPPROVALS, {
      action: "create", name, confirm: true, tool: tool.value, app_id: app.value, valid_days: Number(chosen.value),
    });
  };
  const button = sign.bind(el("button", { text: "Create pre-approval", attrs: { type: "button" } }), create);
  return el("div", { className: "form-box" }, [
    el("h4", { text: "New pre-approval" }),
    field("Tool", tool), field("Application", app),
    el("div", { className: "field" }, [el("span", { text: "Valid for" }), ...days]),
    ...sign.fields, button, sign.status,
    ...(scannable.length ? [] : [note(NO_APPS)]),
  ]);
}
