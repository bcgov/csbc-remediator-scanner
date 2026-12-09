(() => {
  // Static iframes cannot send the token header: ask the API for each task's signed /task-diagram/ URL, then load it.
  const frames = document.querySelectorAll("iframe[data-task-diagram]");
  if (!frames.length || !window.ccToken) return;
  window.ccToken(15000).then((token) => {
    if (!token) return;
    frames.forEach((frame) => {
      fetch("/api/tasks/" + frame.dataset.taskDiagram, { headers: { Authorization: "Bearer " + token } })
        .then((response) => (response.ok ? response.json() : null))
        .then((data) => {
          if (!data || !/^\/task-diagram\//.test(data.diagram_url || "")) return;
          frame.src = data.diagram_url;
          const link = frame.parentElement.querySelector("a[data-task-diagram-link]");
          if (link) link.href = data.diagram_url;
        })
        .catch(() => {});
    });
  });
})();
