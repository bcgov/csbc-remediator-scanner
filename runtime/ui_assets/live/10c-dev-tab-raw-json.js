    // Raw JSON
    const rawCard = card("Raw task JSON", "Paste a task id to see the task and its graph as JSON.");
    const rawId = element("input");
    rawId.type = "text";
    rawId.placeholder = "task id";
    rawId.autocomplete = "off";
    const rawOut = output();
    rawCard.append(controls(rawId, button("Show", () => run(rawOut, () =>
      api("/api/tasks/" + encodeURIComponent(rawId.value.trim()))))), rawOut);

