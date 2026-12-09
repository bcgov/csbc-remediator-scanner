  const TASKS_PER_PAGE = 20;
  const taskView = { tab: "current", query: "", status: "", page: 0 };

  function renderTasks(tasks) {
    const shown = filterTasks(tasks);
    const pageCount = Math.max(1, Math.ceil(shown.length / TASKS_PER_PAGE));
    taskView.page = Math.min(Math.max(taskView.page, 0), pageCount - 1);
    const start = taskView.page * TASKS_PER_PAGE;
    const pageTasks = shown.slice(start, start + TASKS_PER_PAGE);
    note.textContent = tasks.length
      ? "Select a row to see its exploration graph. A verdict of not_evaluated means no measured evaluation yet."
      : "The engine has no tasks yet.";
    const rerender = () => renderTasks(tasks);
    const scroller = element("div", undefined, "task-scroll");
    scroller.append(taskTable(pageTasks));
    wrap.replaceChildren(taskTabs(tasks, rerender), taskToolbar(tasks, shown.length, rerender), scroller,
      taskFooter(shown.length, start, pageCount, rerender));
  }

  async function showDetail() {
    if (!openTask) return;
    try {
      const data = await api("/api/tasks/" + encodeURIComponent(openTask));
      detailProgress.replaceChildren(progressFull(data.task, data.coverage, data));
      if ((data.approval_notes || []).length) detailProgress.append(approvalTable(data.approval_notes));
      detail.hidden = true;
    } catch (error) {
      detail.textContent = String(error.message);
      detail.hidden = false;
    }
  }

  // ---- Progress (Mission Control and Evidence & Tests) -------------------------------------
  // A compact bar for table rows and a full panel (stepper, budget, coverage, time) for one task.
  // The bar shows BUDGET used (rounds and steps), never a made-up "percent done": a task may
  // finish early. State is always text plus an icon, never colour alone. Widths and colours are
  // set through element.style, which the strict CSP allows (inline style attributes are not).

  const STATE = {
    created: ["Created", "var(--muted)", "\u2022"], queued: ["Queued", "var(--muted)", "\u2022"],
    running: ["Running", "var(--accent)", "\u25b6"], pausing: ["Pausing", "var(--muted)", "\u2016"],
    paused: ["Paused", "var(--muted)", "\u2016"],
    awaiting_approval: ["Waiting for human approval", "var(--warning)", "!"],
    completed: ["Completed", "var(--success)", "\u2713"], blocked: ["Blocked", "var(--danger)", "\u2715"],
    failed: ["Failed", "var(--danger)", "\u2715"], cancelled: ["Cancelled", "var(--muted)", "\u2715"],
    interrupted: ["Interrupted", "var(--muted)", "\u2715"],
  };
  const TERMINAL_STATES = new Set(["completed", "blocked", "failed", "cancelled", "interrupted"]);

