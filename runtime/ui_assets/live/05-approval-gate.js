  // One readable line per verification request, so the person approves exactly what will be sent.
  function requestRule(rule) {
    return "status " + rule.status + " and body contains \"" + (rule.body_contains || rule.body_equals) + "\"";
  }

  function requestLine(step, rule) {
    return step.method + " " + step.path + (rule ? " -> " + requestRule(rule) : "");
  }

  function limitsText(limits) {
    const reqs = limits.max_requests ?? limits.max_requests_total;
    const secs = limits.max_seconds;
    const parts = [];
    if (reqs != null) parts.push("at most " + reqs + " requests");
    if (secs != null) parts.push("in " + secs + " seconds");
    return parts.length ? parts.join(" ") : "not recorded";
  }

  function scopeRows(scope) {
    const target = scope.target || {};
    const where = target.url || ((target.host || "?") + ":" + (target.ports || []).join(","));
    const lab = document.getElementById("dev") ? [["Lab container", scope.lab_container]] : [];
    const limits = scope.limits || {};
    const main = [["Tool", scope.tool], ["Target", where], ["Mode", scope.mode || scope.tool],
      ["Limits", limitsText(limits)]];
    const more = [...lab, ["Route / method", scope.route + " / " + scope.method],
      ["Data class", scope.data_class], ["Network class", scope.network_class], ["Run id", scope.run_id]];
    if (scope.effect) more.push(["Effect", scope.effect]);
    const recipe = scope.recipe;
    if (recipe && recipe.control && recipe.probe) {
      const tags = scope.tags || {};
      more.push(["Hypothesis tags", tags.vulnclass + " / " + tags.severity],
        ["1. Control (must work)", requestLine(recipe.control, recipe.control.expected)],
        ["2. Probe (the hypothesis)", requestLine(recipe.probe)],
        ["   Vulnerable if", requestRule(recipe.probe.vulnerable)],
        ["   Not vulnerable if", requestRule(recipe.probe.not_vulnerable)],
        ["Lab image digest", String(scope.revision || "").slice(0, 16) + "..."]);
    }
    return { main, more };
  }

  function rowsTable(rows) {
    const table = document.createElement("table");
    const body = table.createTBody();
    for (const [name, value] of rows) {
      const row = body.insertRow();
      const th = document.createElement("th");
      th.scope = "row";
      th.textContent = name;
      row.append(th);
      cell(row, String(value));
    }
    const wrapTable = element("div", undefined, "table-wrap");
    wrapTable.append(table);
    return wrapTable;
  }

  // The step bar sits in a holder the timer below refills, so it moves after Approve without a redraw.
  async function fillSteps(holder) {
    try { holder.replaceChildren(taskSteps(await call("GET", "/api/tasks/" + encodeURIComponent(holder.dataset.task)))); }
    catch (error) { /* the next tick retries */ }
  }
  setInterval(() => { if (!gate.hidden) gate.querySelectorAll("[data-task]").forEach(fillSteps); }, 4000);

  function approvalCard(item) {
    const box = element("div", undefined, "card");
    const head = element("div", undefined, "card-title");
    const dev = Boolean(document.getElementById("dev"));
    const steps = element("div");
    steps.dataset.task = item.task_id;
    fillSteps(steps);
    head.append(element("h3", "Awaiting approval: " + item.tool));
    box.append(head, steps, element("p", dev
      ? "Type your name and approve to let the agent continue."
      : item.tool === "verify_candidate"
        ? "Task " + String(item.task_id).slice(0, 8) + " waits for the owner to approve this exact request in " +
          "Admin (Verifications tab). Nothing runs until then. This screen cannot approve."
        : "Task " + String(item.task_id).slice(0, 8) + " needs a pre-approval for this exact scope, made in Admin " +
          "(Governance tab). Nothing runs until one matches. This screen cannot approve.", "note"));
    const rows = scopeRows(item.scope || {});
    const details = element("details");
    details.append(element("summary", "More details"), rowsTable(rows.more));
    box.append(rowsTable(rows.main), details);
    if (dev) box.append(approvalControls(item));
    return box;
  }

  function renderApprovals(items) {
    gate.hidden = items.length === 0;
    gate.replaceChildren(...items.map(approvalCard));
  }

  // ---- Launch form (Mission Control) ---------------------------------------------------------
  // The goal, planner, fixture and optional lab container go to POST /api/tasks. A Copilot task
  // sends its goal and graph off this machine, so it needs its own explicit consent box. A lab
  // container makes the engine run real nmap and ZAP against the synthetic lab only.

