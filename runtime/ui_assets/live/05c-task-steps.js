  // FIND -> PROVE -> FIX step bar. A sub-step is lit ONLY by a record the task really has (stage_events,
  // report_sha, remediation, task); without its record it stays grey "waiting", never "done".
  // fix.retest is "fixed: F-01, F-03; still open: F-02" (see remediation_run.py); count the ids on each side.
  function retestCounts(retest) {
    const ids = (text) => (text ? text.split(",").filter((id) => id.trim()).length : 0);
    const fixed = /^fixed:\s*([^;]*)/i.exec(retest || "");
    const open = /still open:\s*(.*)$/i.exec(retest || "");
    return { fixed: ids(fixed && fixed[1]), open: ids(open && open[1]) };
  }

  function stepFlags(data) {
    const events = (kind) => (data.stage_events || []).filter((e) => e.kind === kind).map((e) => e.message);
    const hypotheses = events("hypothesis").map(trkJson);
    const verdicts = data.graph ? trkVerdicts(data.graph) : { confirmed: 0 };
    const fix = data.remediation || {};
    const task = data.task || {};
    // Triage = an agent_why that comes after the first nmap/zap scan (the agent deciding on scan results).
    let scanned = false;
    let triaged = false;
    for (const e of data.stage_events || []) {
      if (e.kind === "toolrun" && /nmap|zap/.test(trkJson(e.message).tool || "")) scanned = true;
      else if (e.kind === "agent_why" && scanned) triaged = true;
    }
    return {
      Approval: events("approval_granted").length + events("approval_preapproved").length > 0,
      Discover: events("toolrun").map(trkJson).some((r) => /nmap|zap/.test(r.tool || "")),
      Triage: triaged,
      Hypothesis: hypotheses.length > 0,
      "Test FAILS = confirmed": hypotheses.some((h) => h.status === "confirmed") || verdicts.confirmed > 0,
      Patch: Boolean(fix.pr_url),
      "Recheck PASSES": retestCounts(fix.retest).fixed > 0,
      Report: Boolean(data.report_sha),
      Accept: task.owner_acceptance === "accepted",
    };
  }

  const STEP_GROUPS = [["FIND", ["Approval", "Discover", "Triage"]],
    ["PROVE", ["Hypothesis", "Test FAILS = confirmed"]], ["FIX", ["Patch", "Recheck PASSES", "Report", "Accept"]]];

  function taskSteps(data) {
    const flags = stepFlags(data);
    const fix = data.remediation || {};
    const active = !data.task || !TERMINAL_STATES.has(data.task.status);
    const all = STEP_GROUPS.flatMap(([, names]) => names).filter((name) => name !== "Accept");
    const real = (names) => names.filter((name) => name !== "Accept");
    // A group is complete only once the next group has started (or the task is terminal).
    const complete = STEP_GROUPS.map(([, names], gi) => {
      const next = STEP_GROUPS[gi + 1];
      if (!active || !next) return real(names).every((name) => flags[name]);
      return real(names).every((name) => flags[name]) && next[1].some((name) => flags[name]);
    });
    const activeIdx = active ? complete.indexOf(false) : -1;
    const activeNames = activeIdx < 0 ? [] : real(STEP_GROUPS[activeIdx][1]);
    const current = activeNames.find((name) => !flags[name]) || activeNames[activeNames.length - 1];
    const doneCount = all.filter((name) => flags[name] && name !== current).length;
    const wrap = element("div", "", "steps");
    wrap.setAttribute("aria-label", "Task steps");
    const bar = element("div", "", "stepbar");
    for (const [gi, [group, names]] of STEP_GROUPS.entries()) {
      const box = element("section", "", "stepbar-group");
      box.dataset.done = String(complete[gi]);
      const segs = element("div", "", "stepbar-segs");
      segs.style.setProperty("--n", String(names.length));
      for (const name of names) {
        // Accept is a human decision: green only when the task record says "accepted", never the current step.
        const human = name === "Accept";
        const isCurrent = !human && active && name === current;
        const done = Boolean(flags[name]) && !isCurrent;
        const state = done ? "done" : isCurrent ? "current" : "waiting";
        const counts = retestCounts(fix.retest);
        const total = counts.fixed + counts.open;
        const label = name === "Patch" && fix.pr_url ? "Patch: PR #" + fix.pr_number
          : name === "Recheck PASSES" && flags[name] && counts.open ? "Recheck: " + counts.fixed + "/" + total + " fixed"
          : human && !flags[name] ? "Accept: pending owner" : name;
        const seg = element("div", "", "stepbar-seg");
        seg.dataset.state = state;
        if (state === "current") seg.setAttribute("aria-current", "step");
        seg.append(element("span", "", "stepbar-fill"), element("span", label, "stepbar-label"));
        segs.append(seg);
      }
      box.append(element("header", group, "stepbar-title"), segs);
      bar.append(box);
    }
    wrap.append(bar, element("p", doneCount + "/" + all.length + " steps", "stepbar-count"));
    if (fix.pr_url) wrap.append(element("span", "waiting for merge: PR #" + fix.pr_number, "note"));
    return wrap;
  }
