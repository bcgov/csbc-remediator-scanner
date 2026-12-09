  // Dense task table: ID | App | Goal | Status | Findings | Approvals | Created | Duration | Actions.
  const TASK_COLUMNS = ["ID", "App", "Goal", "Status", "Findings C/H/M/L", "Approvals",
    "Created at", "Duration", "Actions"];

  function durationText(task) {
    const end = TERMINAL_STATES.has(task.status) ? task.updated_at : Date.now() / 1000;
    if (typeof task.created_at !== "number" || typeof end !== "number") return "n/a";
    const secs = Math.max(0, Math.round(end - task.created_at));
    return secs >= 3600 ? Math.floor(secs / 3600) + "h " + Math.floor(secs % 3600 / 60) + "m"
      : Math.floor(secs / 60) + "m " + (secs % 60) + "s";
  }

  function findingsText(task) {
    const f = task.findings;
    if (!f) return "Not available yet";
    const fix = task.remediation && task.remediation.pr_url ? " \u00b7 fix: PR #" + task.remediation.pr_number : "";
    return [f.critical, f.high, f.medium, f.low].map((n) => n || 0).join("/") + " (" + (f.confirmed || 0) + " confirmed)" + fix;
  }

  function iconButton(label, glyph, onClick) {
    const b = button(glyph, async (event) => { event.stopPropagation(); await onClick(b); });
    b.className = "icon-button";
    b.title = label;
    b.setAttribute("aria-label", label);
    return b;
  }

  function taskActions(task) {
    const box = element("span", undefined, "task-actions");
    box.append(iconButton("View task", "\u25ce", async () => { openTask = task.id; showDetail(); }));
    if (task.status === "completed") box.append(iconButton("View report", "\u2630", () => openReport(task.id)));
    if (ACTIVE.has(task.status)) box.append(iconButton("Cancel", "\u2715", async (b) => {
      b.disabled = true;
      try { await call("POST", "/api/tasks/" + encodeURIComponent(task.id) + "/control", { action: "cancel" }); }
      catch (error) { note.textContent = "Cancel failed: " + error.message; }
      refresh();
    }));
    return box;
  }

  function taskTable(tasks) {
    const table = document.createElement("table");
    const head = table.createTHead().insertRow();
    for (const name of TASK_COLUMNS) head.append(Object.assign(document.createElement("th"), { scope: "col", textContent: name }));
    const body = table.createTBody();
    for (const task of tasks) {
      const row = body.insertRow();
      row.tabIndex = 0;
      row.style.cursor = "pointer";
      cell(row, String(task.id).slice(0, 8));
      cell(row, task.app);
      cell(row, task.goal);
      row.lastElementChild.title = task.goal || "";
      row.lastElementChild.classList.add("goal-cell");
      const status = row.insertCell();
      status.style.whiteSpace = "nowrap";
      status.append(stateBadge(task));
      cell(row, findingsText(task));
      if (!task.findings) row.lastElementChild.className = "note";
      cell(row, "\u2026");
      row.lastElementChild.dataset.approvalsFor = task.id;
      cell(row, when(task.created_at));
      cell(row, durationText(task));
      row.insertCell().append(taskActions(task));
      const choose = () => { openTask = task.id; showDetail(); };
      row.addEventListener("click", choose);
      row.addEventListener("keydown", (event) => { if (event.key === "Enter") choose(); });
    }
    fillApprovals(table);
    return table;
  }

  // One pending-approvals fetch per table draw, counted per task; no per-row requests.
  async function fillApprovals(table) {
    let counts = {};
    try { for (const item of await api("/api/approvals?status=pending")) counts[item.task_id] = (counts[item.task_id] || 0) + 1; }
    catch (error) { counts = null; }
    for (const td of table.querySelectorAll("[data-approvals-for]"))
      td.textContent = counts ? counts[td.dataset.approvalsFor] || 0 : "\u2014";
  }
