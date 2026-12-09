import { el } from "./dom.js";

// Builds the tab buttons and one hidden panel per name; returns {name: panelElement}.
export function initTabs(nav, container, names) {
  const buttons = new Map();
  const panels = new Map();

  const show = (selected) => {
    names.forEach((name) => {
      panels.get(name).hidden = name !== selected;
      buttons.get(name).setAttribute("aria-selected", String(name === selected));
    });
  };

  names.forEach((name) => {
    const button = el("button", { text: name, attrs: { type: "button", role: "tab", "aria-selected": "false" } });
    button.addEventListener("click", () => show(name));
    const panel = el("section", { attrs: { role: "tabpanel" } });
    panel.hidden = true;
    buttons.set(name, button);
    panels.set(name, panel);
    nav.append(button);
    container.append(panel);
  });

  show(names[0]);
  return Object.fromEntries(panels);
}
