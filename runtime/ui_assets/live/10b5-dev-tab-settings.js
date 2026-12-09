    // DEV settings: one row per key the server reports in /api/dev/info .settings (see runtime/dev_settings.py).
    const settingsCard = card("Settings (DEV)",
      "Saved in settings.json beside the data dir; read by the orchestrator's launcher, not by this page.");
    const settingsRows = element("div");
    const settingsOut = output();
    const refreshSettings = async () => {
      settingsRows.replaceChildren();
      let current = {};
      try {
        current = (await call("GET", "/api/dev/info")).settings || {};
      } catch (error) { settingsRows.append(element("p", "Could not read settings: " + error.message, "note")); }
      for (const [settingsKey, settingsValue] of Object.entries(current)) {
        const settingsInput = element("input");
        settingsInput.type = "number"; settingsInput.value = String(settingsValue);
        settingsRows.append(controls(element("strong", settingsKey), element("span", "current: " + settingsValue),
          settingsInput, button("Save", async () => {
            await run(settingsOut, () => call("POST", "/api/dev/settings",
              { key: settingsKey, value: Number(settingsInput.value) }));
            refreshSettings();
          })));
      }
    };
    settingsCard.append(settingsRows, settingsOut);
    manualCard.append(settingsCard);
    refreshSettings();

    // Task budgets: rounds, steps and wall-clock time. Operators set these; they are left
    // unlimited for now (0 = no cap, pending to limit) so the agent can reason without being cut
    // short. Every task records used_rounds / used_steps / elapsed, so real caps can be chosen
    // later once patterns are known.
    const budgetsCard = card("Task budgets (DEV)",
      "Rounds, steps and wall-clock time per task. We (operators) set these. For now all are " +
      "unlimited (0 = pending to limit) so the agent is not cut short mid-reasoning.");
    for (const label of ["Planner rounds (max_rounds)", "Capability steps (max_steps)",
      "Wall-clock seconds (max_seconds)"]) {
      budgetsCard.append(controls(element("strong", label),
        element("span", "current: unlimited (0) · recorded for pattern analysis", "note")));
    }
    manualCard.append(budgetsCard);
