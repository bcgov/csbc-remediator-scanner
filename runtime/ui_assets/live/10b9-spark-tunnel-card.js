    // Spark (DEV): start/stop the Spark model connection (bin/projects/model_tunnel.sh); check mark when up
    const sparkCard = card("Spark", "Connects the scanner to the AI models on the Spark. The click is audited under your name.");
    const sparkMark = element("strong", "? Checking...");
    const sparkModel = element("p", "", "note");
    const sparkName = element("input");
    sparkName.type = "text"; sparkName.placeholder = "your name"; sparkName.autocomplete = "off";
    const sparkOut = output();
    const showSpark = (state) => {
      sparkMark.textContent = state.up ? "✔ Spark connected" : "✖ Spark not connected";
      sparkMark.style.color = state.up ? "var(--success)" : "var(--danger)";
      sparkModel.textContent = state.up ? "Model in use: " + (state.model || "not answering yet") : "";
    };
    const refreshSpark = async () => {
      try { showSpark(await call("GET", "/api/dev/spark-tunnel")); } catch (error) {
        sparkMark.textContent = "? Spark status unavailable: " + error.message; sparkMark.style.color = "";
        sparkModel.textContent = "";
      }
    };
    const sparkAction = (action) => async () => {
      await run(sparkOut, () => call("POST", "/api/dev/spark-tunnel", { action, name: sparkName.value, confirm: true }));
      refreshSpark();
    };
    sparkCard.append(controls(sparkMark, sparkName, button("Start", sparkAction("start")),
      button("Stop", sparkAction("stop")), button("Refresh", refreshSpark)), sparkModel, sparkOut);
    refreshSpark();
