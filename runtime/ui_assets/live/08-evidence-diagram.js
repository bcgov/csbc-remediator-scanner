  // ---- Task diagram (Evidence & Tests): the Archify layered diagram is the only graph view ----
  const evidence = document.getElementById("evidence");
  const graphPanel = document.createElement("div");
  graphPanel.id = "live-graph";
  const graphNote = element("p", "", "note");
  const picker = document.createElement("select");
  picker.setAttribute("aria-label", "Task to show");
  const graphWrap = element("div", undefined, "table-wrap");
  const graphProgress = document.createElement("div");
  graphPanel.append(element("h3", "Task diagram by layers (Archify)"), graphNote, picker, graphProgress, graphWrap);
  if (evidence) evidence.querySelector(".section-heading").insertAdjacentElement("afterend", graphPanel);

  async function drawSelected() {
    if (!picker.value) { graphWrap.replaceChildren(); return; }
    try {
      const data = await api("/api/tasks/" + encodeURIComponent(picker.value));
      const cov = data.coverage || {};
      graphNote.textContent = "This scan checked " + (cov.in_scope_covered || 0) + " of " + (cov.in_scope || 0) +
        " parts in scope; " + (cov.total || 0) + " parts known for this app in total.";
      graphProgress.replaceChildren(progressFull(data.task, cov));
      const shown = graphWrap.querySelector("iframe:not([hidden])");
      const pending = graphWrap.querySelector("iframe[hidden]");
      const latest = pending || shown;
      if (latest && latest.dataset.src === data.diagram_url) return;
      if (!data.diagram_url) {
        if (!shown) graphWrap.replaceChildren(element("p", "Diagram not built yet.", "note"));
        return;
      }
      const frame = element("iframe");
      frame.title = "Task diagram by layers (Archify)"; frame.src = data.diagram_url; frame.dataset.src = data.diagram_url;
      frame.setAttribute("sandbox", "allow-scripts");
      frame.setAttribute("width", "100%"); frame.setAttribute("height", "720");
      if (!shown) { graphWrap.replaceChildren(frame); return; }
      if (pending) pending.remove();
      frame.hidden = true;
      frame.addEventListener("load", () => {
        if (!frame.isConnected) return;
        frame.hidden = false;
        graphWrap.querySelectorAll("iframe").forEach((old) => { if (old !== frame) old.remove(); });
      });
      graphWrap.append(frame);
    } catch (error) {
      graphNote.textContent = "Diagram unavailable: " + error.message;
    }
  }
