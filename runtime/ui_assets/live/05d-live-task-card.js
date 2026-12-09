  // ---- Live task card: one card per active task ; a finished task leaves Live on the next refresh ----
  const liveCards = new Map();

  const stageSentence = (event) => (window.csbcStageSentence && window.csbcStageSentence(event.kind, event.message)) || String(event.kind).replace(/_/g, " ");
  const DECISIONS = /^(agent_why|hypothesis|telemetry|toolrun|pygate|planner_run|remediation|approval_granted)$/;
  const LOG_KIND = { approval_granted: "approval", planner_run: "planner" };
  function eventLine(event) {
    const h = event.kind === "hypothesis" ? trkJson(event.message) : null, kind = LOG_KIND[event.kind] || event.kind;
    const stamp = new Date(event.at * 1000).toLocaleTimeString("en-GB", { hour12: false });
    const tone = h && h.status === "confirmed" ? " log-confirmed" : "";
    return element("div", "[" + stamp + "]  " + kind.padEnd(9) + " " + stageSentence(event), "log-line log-" + kind + tone + (DECISIONS.test(event.kind) ? "" : " log-chore"));
  }
  const terminalLog = (lines, active) => lines.concat(active ? [element("div", "\u258c", "log-line log-cursor")] : []);

  function tickPlanning() {
    document.querySelectorAll("[data-since]").forEach((line) => { line.textContent = (line.dataset.run || "Planning: the agent is choosing the next check...") +
      " " + Math.max(0, Math.round(Date.now() / 1000 - Number(line.dataset.since))) + " s"; });
  }
  setInterval(tickPlanning, 1000);

  function liveRow(label) {
    const row = element("div", undefined, "live-row"), body = element("div");
    row.append(element("span", label, "live-row-label"), body);
    return { row, body };
  }
  const emptyNote = (text) => element("p", text, "live-empty");
  const BLANK_SCOPE = [["Tool", "\u2014"], ["Target", "\u2014"], ["Mode", "\u2014"], ["Limits", "\u2014"]];

  function newLiveCard(task) {
    const box = element("div", undefined, "card"), head = element("div", undefined, "card-title");
    head.append(element("h3", "Live: " + task.app + " \u00b7 task " + String(task.id).slice(0, 8) + (task.model ? " \u00b7 model " + task.model : "")));
    const part = {}, rows = ["steps", "now", "events", "approvals", "end"].map((name, i) => {
      const r = liveRow(["Steps", "Now", "Decisions", "Approval", "Result"][i]); part[name] = r.body; return r.row; });
    part.plan = element("span", "Idle");
    [part.count, part.top] = [element("strong"), element("div", "", "live-terminal")];
    part.events.append(part.count, part.top); part.now.append(part.plan);
    box.append(head, ...rows); return { box, part, approvalKey: null, endKey: null };
  }

  function nowText(task, last, pending, running) {
    if (TERMINAL_STATES.has(task.status)) return "";
    if (pending) return "Waiting for your approval";
    if (task.status !== "running") return "Idle";
    if (running) return "Running " + running.tool + (running.mode ? " (" + running.mode + ")" : "") + "\u2026";
    return null;
  }

  function updateLiveCard(card, task, data, approvals) {
    const { part } = card, events = data.stage_events || [], last = events[events.length - 1], decisions = events.filter((e) => DECISIONS.test(e.kind));
    part.steps.replaceChildren(taskSteps(data));
    const why = events.filter((e) => e.kind === "agent_why").pop(), plan = why ? trkJson(why.message) : {};
    const running = task.status === "running" && last && /^approval_(consumed|granted)$/.test(last.kind) && !approvals.length ? { tool: plan.tool || "tool", mode: plan.mode } : null;
    const text = nowText(task, last, approvals.length, running), ticking = text === null || Boolean(running);
    part.plan.dataset.since = last ? last.at : part.plan.dataset.since || Date.now() / 1000;
    if (running) part.plan.dataset.run = text; else delete part.plan.dataset.run;
    if (ticking) tickPlanning(); else { delete part.plan.dataset.since; part.plan.textContent = text || "Finished: " + task.status; }
    part.count.textContent = "Decisions " + decisions.length;
    const active = !TERMINAL_STATES.has(task.status), lines = events.length ? events.map(eventLine) : [element("div", "No events yet", "log-line log-planner")];
    if (running) { const live = element("div", "", "log-line log-running"); live.dataset.since = last.at; live.dataset.run = running.tool + " running\u2026"; lines.push(live); }
    part.top.replaceChildren(...terminalLog(lines, active)); tickPlanning();
    part.top.scrollTop = part.top.scrollHeight;
    const approvalKey = approvals.map((item) => item.id).join(",");
    if (approvalKey !== card.approvalKey) {
      card.approvalKey = approvalKey;
      const item = approvals[0], dev = Boolean(document.getElementById("dev"));
      const rows = item ? scopeRows(item.scope || {}) : { main: BLANK_SCOPE, more: [] };
      const nodes = [rowsTable(rows.main), emptyNote(item ? approvals.length + " pending" : "No approval pending \u00b7 0 pending")];
      if (item && dev) nodes.push(approvalControls(item));
      else { const off = [element("input"), button("Approve this scope", () => {}), button("Deny", () => {})];
        off.forEach((c) => { c.disabled = true; }); off[0].placeholder = "Your name"; nodes.push(controls(...off)); }
      part.approvals.replaceChildren(...nodes);
    }
    if (card.endKey !== "active") { card.endKey = "active"; part.end.replaceChildren(emptyNote("In progress")); }
  }
  // One DOM card per task id, updated in place; redraws only when something changed.
  async function renderLive(tasks, pending) {
    const shown = tasks.filter((task) => ACTIVE.has(task.status));
    const datas = await Promise.all(shown.map((task) =>
      call("GET", "/api/tasks/" + encodeURIComponent(task.id)).catch(() => ({}))));
    const key = JSON.stringify([shown.map((t, i) => [t.id, t.status, (datas[i].stage_events || []).length]), pending.map((p) => p.id)]);
    if (key === pendingKey) return;
    pendingKey = key;
    const own = new Set(shown.map((task) => task.id));
    for (const id of [...liveCards.keys()]) if (!own.has(id)) liveCards.delete(id);
    const cards = shown.map((task, i) => {
      if (!liveCards.has(task.id)) liveCards.set(task.id, newLiveCard(task));
      const card = liveCards.get(task.id);
      updateLiveCard(card, task, datas[i], pending.filter((item) => item.task_id === task.id));
      return card.box;
    });
    const rest = pending.filter((item) => !own.has(item.task_id));
    const all = [...cards, ...rest.map(approvalCard)];
    gate.hidden = false;
    gate.replaceChildren(...(all.length ? all : [readyCard()]));
  }
