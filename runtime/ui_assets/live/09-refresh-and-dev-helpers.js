  function updatePicker(tasks) {
    const keep = picker.value;
    picker.replaceChildren();
    for (const task of tasks) {
      picker.append(new Option(String(task.id).slice(0, 8) + " · " + task.goal + " · " + task.status, task.id));
    }
    const want = picker.dataset.want;
    if (want && tasks.some((task) => task.id === want)) { picker.value = want; delete picker.dataset.want; }
    else if (tasks.some((task) => task.id === keep)) picker.value = keep;
    graphNote.textContent = tasks.length ? graphNote.textContent : "The engine has no tasks yet.";
    return drawSelected();
  }
  picker.addEventListener("change", drawSelected);

  let lastTasksJson = "";

  async function refresh() {
    if (!token) {
      note.textContent = "No token. Open the URL that `python3 -m runtime serve` printed, " +
        "including the part after #.";
      return;
    }
    const mine = ++refreshSeq;
    try {
      const tasks = await api("/api/tasks");
      if (mine !== refreshSeq) return;  // a newer refresh started meanwhile; drop this stale answer
      anyActive = tasks.some((task) => ACTIVE.has(task.status));
      const tasksJson = JSON.stringify(tasks);  // redraw only on change, so a Cancel click is not lost
      if (tasksJson !== lastTasksJson) { lastTasksJson = tasksJson; renderTasks(tasks); }
      // Keep what the person is typing: only redraw the cards when the set of requests changes.
      const pending = await api("/api/approvals?status=pending");
      if (mine !== refreshSeq) return;
      await renderLive(tasks, pending);
      await updatePicker(tasks);
      if (openTask) await showDetail();
    } catch (error) {
      note.textContent = "Engine unreachable: " + error.message;
    }
  }

  // ---- 99 DEV tab -------------------------------------------------------------------------
  // Only built when the server was started with `--dev`: without it /api/dev/* answers 404
  // and no tab appears. Every action stays inside the engine's own data directory.

  async function call(method, path, body) {
    const response = await fetch(path, {
      method,
      headers: Object.assign({ Authorization: "Bearer " + token },
        body === undefined ? {} : { "Content-Type": "application/json" }),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || path + " returned " + response.status);
    return data;
  }

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function card(titleText, noteText) {
    const box = element("div", undefined, "card");
    const head = element("div", undefined, "card-title");
    head.append(element("h3", titleText));
    box.append(head);
    if (noteText) box.append(element("p", noteText, "note"));
    return box;
  }

  function output() {
    const pre = element("pre", "");
    pre.hidden = true;
    return pre;
  }

  async function run(pre, action) {
    pre.hidden = false;
    pre.textContent = "Working...";
    try {
      pre.textContent = JSON.stringify(await action(), null, 2);
    } catch (error) {
      pre.textContent = "Error: " + error.message;
    }
  }

  function button(label, onClick) {
    const control = element("button", label);
    control.type = "button";
    control.addEventListener("click", onClick);
    return control;
  }

