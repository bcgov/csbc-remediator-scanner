  function progressCompact(task) {
    const box = document.createElement("div");
    box.style.minWidth = "11rem";
    box.append(budgetBar(task, 8));
    const line = element("div", undefined, "note");
    line.append(summary(task).text);
    box.append(line);
    return box;
  }

  function progressFull(task, coverage, data) {
    const box = document.createElement("div");
    box.style.display = "grid";
    box.style.gap = ".6rem";
    box.style.margin = ".6rem 0";

    const failedStop = TERMINAL_STATES.has(task.status) && task.status !== "completed";
    if (data) box.append(taskSteps(data));  // same bar as the approval card; the detail response places the task

    // Budget bar with its label row and a live-region status line.
    const head = document.createElement("div");
    head.style.display = "flex";
    head.style.justifyContent = "space-between";
    head.style.gap = ".6rem";
    head.append(element("span", "Budget used \u00b7 " + summary(task).text, "note"), stateBadge(task));
    const status = element("p", STATE[task.status] ? STATE[task.status][0] : task.status, "note");
    status.setAttribute("aria-live", "polite");
    status.hidden = true;
    box.append(head, budgetBar(task, 4), status);
    if (failedStop && task.error) {
      box.append(element("p", "Why it stopped: " + task.error, "note"));  // the engine's own reason
    }
    if (task.status === "awaiting_approval") {
      box.append(element("p", "Nothing runs until a pre-approval made in Admin matches this scope. " +
        "The time budget restarts when it does.", "note"));
    }

    // Coverage: how many known assets a completed intent already touched.
    if (coverage && coverage.total > 0) box.append(...coverageParts(coverage));

    // Time left: only while the clock runs (it restarts after an approval).
    if ((task.status === "running" || task.status === "queued") && task.deadline && task.max_seconds) {
      const left = task.deadline - Date.now() / 1000;
      const fraction = Math.min(1, Math.max(0, left / task.max_seconds));
      box.append(element("span", "Time left " + seconds(left), "note"),
        track(fraction, fraction < 0.2 ? "var(--warning)" : "var(--accent)", 6, false));
    }
    return box;
  }

  // ---- Human approval gate (Mission Control) -----------------------------------------------
  // A scan never starts on its own: the engine files an approval request with the exact scope
  // and waits. Only a person pressing Approve here lets it run; Deny blocks the whole task.
  // The name is a label for the record, not a login. Scope values use textContent only.

