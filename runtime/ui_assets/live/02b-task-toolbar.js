  // Task list chrome: Current/Archived tabs, search + status filter + count, "+ New task", footer.
  const DAY_SECONDS = 86400;

  function isCurrentTask(task) {
    return ACTIVE.has(task.status) || Date.now() / 1000 - (task.updated_at || task.created_at || 0) < DAY_SECONDS;
  }

  function filterTasks(tasks) {
    const query = taskView.query.trim().toLowerCase();
    return tasks.filter((task) => (taskView.tab === "current") === isCurrentTask(task)
      && (!taskView.status || task.status === taskView.status)
      && (!query || [task.id, task.app, task.goal].some((v) => String(v || "").toLowerCase().includes(query))));
  }

  function taskTabs(tasks, rerender) {
    const bar = element("div", undefined, "task-tabs");
    bar.setAttribute("role", "tablist");
    for (const [key, label] of [["current", "Current tasks"], ["archived", "Archived"]]) {
      const tab = button(label, () => { taskView.tab = key; taskView.page = 0; rerender(); });
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-selected", String(taskView.tab === key));
      bar.append(tab);
    }
    return bar;
  }

  function taskToolbar(tasks, count, rerender) {
    const bar = element("div", undefined, "task-toolbar");
    const search = document.createElement("input");
    search.type = "search";
    search.id = "task-search";
    search.placeholder = "Search id / app / goal";
    search.setAttribute("aria-label", "Search tasks");
    search.value = taskView.query;
    search.addEventListener("input", () => {
      taskView.query = search.value;
      taskView.page = 0;
      rerender();
      const again = document.getElementById("task-search");
      again.focus();
      again.setSelectionRange(again.value.length, again.value.length);
    });
    const status = document.createElement("select");
    status.setAttribute("aria-label", "Filter by status");
    status.append(new Option("All statuses", ""));
    for (const name of Object.keys(STATE)) status.append(new Option(STATE[name][0], name));
    status.value = taskView.status;
    status.addEventListener("change", () => { taskView.status = status.value; taskView.page = 0; rerender(); });
    const create = button("+ New task", () => {});
    create.id = "new-task-button";
    create.className = "primary";
    bar.append(search, status, element("span", count + "/" + tasks.length + " tasks", "note task-count"), create);
    return bar;
  }

  function taskFooter(total, start, pageCount, rerender) {
    const bar = element("div", undefined, "task-footer");
    const prev = button("Previous", () => { taskView.page -= 1; rerender(); });
    const next = button("Next", () => { taskView.page += 1; rerender(); });
    prev.disabled = taskView.page === 0;
    next.disabled = taskView.page >= pageCount - 1;
    const from = total ? start + 1 : 0;
    bar.append(element("span", TASKS_PER_PAGE + " per page \u00b7 " + from + "-" +
      Math.min(start + TASKS_PER_PAGE, total) + " / " + total + " total", "note"), prev, next);
    return bar;
  }
