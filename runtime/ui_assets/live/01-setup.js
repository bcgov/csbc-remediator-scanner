// Live overlay for the Agent Control Center, served by runtime/ui.py at /live.js.
// It adds a "Live tasks" panel to Mission Control from the engine's JSON API.
// Every value is written with textContent (task goals and graph labels may come from a
// target or a model, so nothing is ever parsed as HTML). The static views are untouched.
(() => {
  "use strict";

  // The page URL carries the token as "#token=...". The dashboard uses the hash to switch
  // views, so keep the token in memory and remove it from the address bar.
  const match = /(?:^|[#&])token=([0-9a-f]+)/.exec(location.hash);
  // sessionStorage (this tab only) lets a plain refresh keep working after the hash is gone.
  // It may throw or be empty (private window), so every access is guarded.
  let token = match ? match[1] : null;
  try {
    if (token) sessionStorage.setItem("csbc-token", token);
    else token = sessionStorage.getItem("csbc-token");
  } catch (error) { /* page still works while the token is in the URL */ }
  // A link like "#mission&token=..." opens that view: remember it, drop the token, then go there.
  const view = /^#([a-z]+)&/.exec(location.hash);
  if (match) history.replaceState(null, "", location.pathname + location.search);
  if (view) location.hash = view[1];

  const section = document.getElementById("mission");
  if (!section) return;

  const panel = document.createElement("div");
  panel.id = "live-tasks";
  const title = document.createElement("h3");
  title.textContent = "Live tasks";
  const note = document.createElement("p");
  note.className = "note";
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  wrap.tabIndex = 0;
  const detail = document.createElement("pre");
  detail.hidden = true;
  const launch = document.createElement("div");
  launch.className = "card";
  const gate = document.createElement("div");
  gate.className = "card";
  gate.hidden = true;
  const detailProgress = document.createElement("div");
  panel.append(title, gate, launch, note, wrap, detailProgress, detail);
  const heading = section.querySelector(".section-heading");
  heading.insertAdjacentElement("afterend", panel);

  // A wrapping row of controls with even spacing (inline style attributes are blocked by the CSP,
  // so spacing is set through element.style).
  function controls(...items) {
    const row = document.createElement("div");
    row.style.display = "flex";
    row.style.flexWrap = "wrap";
    row.style.alignItems = "center";
    row.style.gap = ".5rem";
    row.style.margin = ".6rem 0";
    row.append(...items);
    return row;
  }

  const COLUMNS = ["id", "app", "goal", "planner", "status", "progress", "verdict", "report", "created", "action"];
  const ACTIVE = new Set(["queued", "running", "paused", "pausing", "awaiting_approval"]);
  let openTask = null;

  function cell(row, text) {
    const td = document.createElement("td");
    td.textContent = text == null ? "" : String(text);
    if (td.textContent.length <= 24) td.style.whiteSpace = "nowrap";  // short values never split mid-word
    row.append(td);
  }

  function when(seconds) {
    return typeof seconds === "number" ? new Date(seconds * 1000).toLocaleString() : "n/a";
  }

  async function api(path) {
    const response = await fetch(path, { headers: { Authorization: "Bearer " + token } });
    if (!response.ok) throw new Error(path + " returned " + response.status);
    return response.json();
  }

