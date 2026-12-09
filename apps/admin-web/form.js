import { el } from "./dom.js";

const NAME_KEY = "csbc-admin-name";
const MAX_NAME = 64;
const NAME_PATTERN = new RegExp(`^[A-Za-z0-9 @_.-]{1,${MAX_NAME}}$`);
const NAME_LABEL = "Your name";
const SAVED = "Saved.";
const NEED_INPUT = `Enter your name (1 to ${MAX_NAME} letters, digits, space, @ _ . -) and tick the box first.`;
const ERROR_CLASS = "error";
const flashes = new Map();

function loadName() {
  try { return localStorage.getItem(NAME_KEY) || ""; } catch (e) { return ""; }
}

function saveName(name) {
  try { localStorage.setItem(NAME_KEY, name); } catch (e) { /* storage unavailable */ }
}

export const field = (labelText, control) =>
  el("label", { className: "field" }, [el("span", { text: labelText }), control]);

// Name + confirmation checkbox + status line shared by every write form.
// Buttons registered with bind() stay disabled until the sign-off is valid.
// key identifies the form, so "Saved." survives the re-render that follows a reload.
export function signoff({ key, ackText, onDone }) {
  const input = el("input", { attrs: { type: "text", maxlength: String(MAX_NAME), autocomplete: "off" } });
  input.value = loadName();
  const box = el("input", { attrs: { type: "checkbox" } });
  const status = el("p", { className: "form-status", attrs: { role: "status" } });
  const buttons = [];
  let busy = false;

  const ready = () => NAME_PATTERN.test(input.value) && box.checked;
  const refresh = () => buttons.forEach((b) => { b.disabled = busy || !ready(); });
  const show = (text, isError) => {
    status.textContent = text;
    status.className = isError ? `form-status ${ERROR_CLASS}` : "form-status";
  };

  async function run(action) {
    if (!ready()) return show(NEED_INPUT, true);
    busy = true;
    refresh();
    show("", false);
    try {
      await action(input.value);
      saveName(input.value);
      flashes.set(key, SAVED);
      await onDone();
    } catch (error) {
      show(error.message, true);
    } finally {
      busy = false;
      refresh();
    }
  }

  function bind(button, action) {
    buttons.push(button);
    button.addEventListener("click", () => run(action));
    refresh();
    return button;
  }

  [input, box].forEach((control) => control.addEventListener("input", refresh));
  show(flashes.get(key) || "", false);
  flashes.delete(key);
  const fields = [field(NAME_LABEL, input), el("label", { className: "ack" }, [box, el("span", { text: ackText })])];
  return { fields, status, bind };
}
