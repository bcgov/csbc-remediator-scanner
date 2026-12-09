    // Health: one bar per layer from /api/health (read-only; Docker is asked only when this runs)
    const healthCard = card("Health", "One dot per layer. Healthy = checked now and fine. Not connected = " +
      "exists but nothing uses it yet. Degraded = something is wrong. Unknown = cannot be checked from here.");
    const HEALTH_COLORS = { healthy: "var(--success)", not_connected: "var(--muted)", degraded: "var(--warning)",
      unknown: "var(--muted)" };
    const DOT_SIZE = "12px";
    const DOT_GAP = ".5rem";
    const healthBody = element("div");
    const overallOf = (items) => items.some((item) => item.status === "degraded") ? "degraded"
      : items.every((item) => item.status === "healthy") ? "healthy" : "not_connected";
    const healthRow = (title, status, checks) => {
      const row = element("div");
      const dot = element("span");
      dot.title = status.replace("_", " ");
      dot.style.cssText = "display:inline-block;border-radius:50%;width:" + DOT_SIZE + ";height:" + DOT_SIZE +
        ";margin-right:" + DOT_GAP + ";background:" + HEALTH_COLORS[status];
      const head = element("strong", title + ": " + status.replace("_", " "));
      row.append(dot, head, element("p", checks.map((item) => item.name + " (" + item.status.replace("_", " ") +
        "): " + item.detail).join(" | "), "note"));
      return row;
    };
    const refreshHealth = async () => {
      healthBody.replaceChildren();
      try {
        const report = await call("GET", "/api/health");
        for (const layer of report.layers) healthBody.append(healthRow(layer.title, layer.status, layer.checks));
        healthBody.append(healthRow("Agents", overallOf(report.agents), report.agents));
      } catch (error) { healthBody.append(element("p", "Health unavailable: " + error.message, "note")); }
    };
    healthCard.append(button("Refresh health", refreshHealth), healthBody);
    refreshHealth();

