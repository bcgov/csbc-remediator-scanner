    // Telemetry (DEV): per day and tool, runs, tool-reported counts and verdicts from /api/metrics (counts only)
    const telemetryCard = card("Telemetry", "Per day and tool: runs, counts the tool reported, and verdicts. " +
      "Credits have no source yet.");
    const telemetryBody = element("div");
    const pairs = (map) => Object.entries(map || {}).map(([key, value]) => key + "=" + value).join(", ") || "none";
    const refreshTelemetry = async () => {
      telemetryBody.replaceChildren();
      try {
        const metrics = await call("GET", "/api/metrics");
        const days = Object.keys(metrics.by_day).sort().reverse();
        if (!days.length) telemetryBody.append(element("p", "No runs recorded yet.", "note"));
        for (const day of days) {
          telemetryBody.append(element("strong", day));
          for (const [tool, item] of Object.entries(metrics.by_day[day])) {
            telemetryBody.append(element("p", tool + ": runs " + item.runs + " | counts " + pairs(item.counts) +
              " | verdicts " + pairs(item.verdicts), "note"));
          }
        }
        telemetryBody.append(element("p", "Credits: " + (metrics.credits === null ? "sin fuente todavía" :
          JSON.stringify(metrics.credits)), "note"));
      } catch (error) { telemetryBody.append(element("p", "Telemetry unavailable: " + error.message, "note")); }
    };
    telemetryCard.append(button("Refresh telemetry", refreshTelemetry), telemetryBody);
    refreshTelemetry();

