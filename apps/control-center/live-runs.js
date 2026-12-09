(() => {
  // Live Run history: served inline by the scanner (hashed CSP); same-origin JSON only.
  const section = document.getElementById("mission");
  if (!section) return;
  let token = null;
  try { token = sessionStorage.getItem("csbc-token"); } catch (error) { /* no token */ }
  const body = section.querySelector("tbody"), count = section.querySelector("[data-count]");
  const search = section.querySelector('input[type="search"]'), appFilter = section.querySelector("[data-app-filter]");
  const LIVE = ["queued", "running", "pending", "started", "paused"];
  let timer = null, last = "";
  const NONE = "not recorded";
  const get = async (path) => {
    const response = await fetch(path, { headers: { Authorization: "Bearer " + token } });
    if (!response.ok) throw new Error(path + " " + response.status); return response.json();
  };
  const el = (tag, text) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; return node; };
  const val = (value) => (value === undefined || value === null || value === "" ? NONE : String(value));
  function show() {
    const query = search ? search.value.trim().toLowerCase() : "";
    const app = appFilter ? appFilter.value : "";
    let shown = 0;
    for (const row of body.rows) {
      row.hidden = !row.textContent.toLowerCase().includes(query) || (app !== "" && row.dataset.app !== app);
      if (!row.hidden) shown++;
    }
    count.textContent = shown + " of " + body.rows.length + " records shown";
  }
  function confirmed(data) {
    const seen = new Set(), out = []; for (const e of data.stage_events || []) {
      if (e.kind !== "hypothesis") continue;
      let h = {}; try { h = JSON.parse(e.message); } catch (error) { continue; }
      const key = h.subject + "|" + h.claim; if (h.status !== "confirmed" || seen.has(key)) continue; seen.add(key);
      out.push(val(h.subject) + " · " + (h.cvss_scored ? "CVSS " + val(h.cvss_scored.score) + " " + val(h.cvss_scored.rating) : "CVSS n/a"));
    }
    return out;
  }
  function detailView(data) {
    const box = el("div"), list = el("ol"); box.className = "record-detail"; list.className = "timeline";
    for (const event of data.stage_events || []) {
      const item = el("li");
      const text = window.csbcStageSentence(event.kind, event.message), when = event.at ? new Date(event.at * 1000).toLocaleString() : NONE;
      item.append(el("strong", val(event.kind)), el("span", (text === null ? val(event.message) : text) + " · " + when));
      if (text !== null) { const raw = el("details"); raw.append(el("summary", "raw"), el("pre", val(event.message))); item.append(raw); }
      list.append(item);
    }
    const task = data.task || {}, cov = data.coverage || {};
    const checked = cov.in_scope === undefined || cov.in_scope === null ? NONE : "checked " + (cov.in_scope_covered || 0) + " of " + (cov.in_scope || 0) + " parts";
    box.append(el("p", "Planner: " + val(task.planner) + " · Rounds: " + val(task.used_rounds) + " · Steps: " + val(task.used_steps) + " · Coverage: " + checked));
    box.append((data.stage_events || []).length ? list : el("p", "Stage rows: " + NONE));
    return box;
  }
  function addRow(task, open) {
    const row = body.insertRow();
    row.dataset.record = ""; row.dataset.app = task.app || "";
    const details = el("details"), date = task.created_at ? new Date(task.created_at * 1000).toISOString().slice(0, 10) : NONE;
    details.append(el("summary", "Run " + date + " " + val(task.id).slice(0, 8) + " " + val(task.goal)));
    const slot = el("p", "Open to load the stage rows."); details.append(slot);
    const stage = el("td", "…"), rows = el("td", "…"); let loaded = false;
    details.addEventListener("toggle", async () => {
      if (!details.open || loaded) return; loaded = true;
      try {
        const data = await get("/api/tasks/" + task.id);
        slot.replaceWith(detailView(data));
        rows.textContent = String((data.stage_events || []).length);
        const vulns = confirmed(data), found = (data.findings || []).map((f) => [val(f.id || f.label), f.severity, f.cvss && "CVSS " + f.cvss].filter(Boolean).join(" · "));
        stage.textContent = vulns.length ? vulns.join("; ") : found.length ? found.join("; ") : "none";
      } catch (error) { loaded = false; slot.textContent = "Detail unavailable: " + error.message; }
    });
    const verdict = el("td"), v = task.verification, badge = el("span", val(task.status)); badge.className = "badge";
    verdict.append(badge, " " + (v ? "confirmed " + (v.confirmed || 0) + " / not reproduced " + (v.not_reproduced || 0) : "confirmed " + NONE));
    const first = el("td"); first.append(details); row.append(first, el("td", val(task.app)), stage, verdict, rows);
    if (open) details.open = true;
  }
  const sig = (tasks) => tasks.map((t) => t.id + ":" + t.status).join();
  function schedule(tasks) {
    clearTimeout(timer);
    if (!document.hidden && tasks.some((t) => LIVE.includes(t.status))) timer = setTimeout(() => load(true), 5000);
  }
  async function load(quiet) {
    if (!token) { count.textContent = "No token: open the scanner URL to see live runs."; return; }
    if (!quiet) count.textContent = "Loading live runs...";
    try {
      const tasks = await get("/api/tasks");
      schedule(tasks);
      if (quiet && sig(tasks) === last) return;
      last = sig(tasks);
      const opened = new Set([...body.querySelectorAll("details[open]")].map((d) => d.textContent.split(" ")[2]));
      body.replaceChildren();
      tasks.forEach((t) => addRow(t, opened.has(val(t.id).slice(0, 8))));
      for (const option of appFilter ? [...new Set(tasks.map((t) => t.app).filter(Boolean))] : []) {
        if (![...appFilter.options].some((o) => o.value === option)) appFilter.append(new Option(option, option));
      }
      show();
    } catch (error) { count.textContent = "Live runs unavailable: " + error.message; if (quiet) timer = setTimeout(() => load(true), 5000); }
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(true); else clearTimeout(timer); });
  if (search) search.addEventListener("input", show);
  if (appFilter) appFilter.addEventListener("change", show);
  load();
})();
