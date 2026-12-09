// Shared with live-runs.js (one inline script): one readable sentence per stage kind, or null.
window.csbcStageSentence = (kind, message) => {
  let d; try { d = JSON.parse(message); } catch (error) { return null; }
  if (!d || typeof d !== "object" || Array.isArray(d)) return null;
  const vf = (x, w = "n/a") => (x === undefined || x === null || x === "" ? w : x);
  const g = d.gate || {}, c = d.counts || {}, n = (x, w) => (x === undefined || x === null ? "" : x + " " + w);
  if (kind === "planner_run") return "Planner " + vf(d.planner) + " ran " + vf(n(d.calls, "call(s)"), "0 call(s)") + " in " + vf(d.seconds) + " s";
  if (kind === "agent_why") return "Agent chose " + vf(d.tool) + " (" + vf(d.mode) + "): " + vf(d.why);
  if (kind === "telemetry") return vf(d.tool) + ": " + (Object.entries(c).map(([k, x]) => vf(x, 0) + " " + k.replace(/_/g, " ")).join(", ") || "no counts") + ", verdict " + vf(d.verdict);
  if (kind === "toolrun") return vf(d.tool) + " " + vf(g.mode, "") + ": exit " + vf(d.exit) + " in " + vf(d.seconds) + " s, gate " + vf(g.verdict);
  if (kind === "hypothesis") return vf(d.subject) + ": " + vf(d.status) + ", " + (d.cvss_scored ? "CVSS " + vf(d.cvss_scored.score) + " " + vf(d.cvss_scored.rating) : "CVSS n/a");
  if (kind === "pygate") return "Gate " + vf(d.verdict) + " " + vf(d.tool) + (d.reason ? " (" + d.reason + ")" : "");
  return null;
};
(() => {
  // Live Findings: served inline by the scanner (hashed CSP); same-origin JSON only.
  const section = document.getElementById("findings");
  if (!section) return;
  let token = null;
  try { token = sessionStorage.getItem("csbc-token"); } catch (error) { /* no token */ }
  const body = section.querySelector("tbody");
  const count = section.querySelector("[data-count]");
  const search = section.querySelector('input[type="search"]');
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Refresh live findings";
  let sev = "All";
  const bar = document.createElement("span");
  for (const name of ["All", "Critical", "High", "Medium", "Low", "Unrated"]) {
    const chip = document.createElement("button");
    chip.type = "button"; chip.textContent = name; chip.dataset.sev = name;
    chip.setAttribute("aria-pressed", String(name === sev));
    chip.addEventListener("click", () => {
      sev = name;
      for (const c of bar.children) c.setAttribute("aria-pressed", String(c.dataset.sev === sev));
      show();
    });
    bar.append(chip);
  }
  bar.style.cssText = "display:inline-flex;gap:var(--space-1,4px);flex-wrap:wrap;margin-inline-start:var(--space-2,8px)";
  section.querySelector(".section-heading").append(button, bar);
  // Rating comes only from the finding data (CVSS rating); a finding without one is "unrated", never guessed.
  const rating = (row) => row.dataset.rating || "unrated";
  const rated = (finding) => { const m = /^(critical|high|medium|low)$/i.exec(String(finding.rating || finding.severity || "").trim()); return m ? m[1].toLowerCase() : "unrated"; };
  const get = async (path) => {
    const response = await fetch(path, { headers: { Authorization: "Bearer " + token } });
    if (!response.ok) throw new Error(path + " " + response.status);
    return response.json();
  };
  const cell = (text) => { const td = document.createElement("td"); td.textContent = text; return td; };
  function show() {
    const query = search ? search.value.trim().toLowerCase() : "";
    let shown = 0;
    for (const row of body.rows) {
      row.hidden = !row.textContent.toLowerCase().includes(query) || (sev !== "All" && rating(row) !== sev.toLowerCase());
      if (!row.hidden) shown++;
    }
    count.textContent = shown + " of " + body.rows.length + " live findings shown";
  }
  async function load() {
    if (!token) { count.textContent = "No token: open the scanner URL to see live findings."; return; }
    count.textContent = "Loading live findings...";
    try {
      const tasks = await get("/api/tasks");
      const details = await Promise.all(tasks.slice(0, 25).map((task) => get("/api/tasks/" + task.id)));
      body.replaceChildren();
      details.forEach((detail, index) => {
        for (const finding of detail.findings || []) {
          const row = body.insertRow();
          row.dataset.rating = rated(finding);
          row.append(cell(finding.label), cell(tasks[index].app || ""), cell(finding.verdict),
            cell(finding.summary + " (task " + tasks[index].id + ")"));
        }
      });
      for (const note of document.querySelectorAll(".snapshot")) note.textContent = "Findings: live from the scanner DB · " + new Date().toLocaleTimeString();
      show();
    } catch (error) { count.textContent = "Live findings unavailable: " + error.message; }
  }
  button.addEventListener("click", load);
  if (search) search.addEventListener("input", show);
  load();
})();
