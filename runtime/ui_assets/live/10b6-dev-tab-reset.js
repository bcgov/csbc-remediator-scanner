    // Reset app state (DEV): restarts the chosen app's synthetic lab container so a scan starts from fresh data.
    // Hook for later: the health indicator can call resetAppNow(appId) when it turns red; today only this click does.
    const appResetCard = card("Reset app state",
      "Restarts the chosen application's lab container (synthetic data only). Type RESET to enable the button. " +
      "It is refused while a task is running.");
    const appResetPick = element("select");
    const appResetConfirm = element("input");
    appResetConfirm.type = "text"; appResetConfirm.placeholder = "RESET"; appResetConfirm.autocomplete = "off";
    const appResetOut = output();
    const resetAppNow = (appId) => run(appResetOut, () => call("POST", "/api/dev/reset", { app_id: appId, confirm: "RESET" }));
    const appResetButton = button("Reset app", async () => {
      await resetAppNow(appResetPick.value);
      appResetConfirm.value = "";
      appResetButton.disabled = true;
    });
    appResetButton.disabled = true;
    appResetConfirm.addEventListener("input", () => { appResetButton.disabled = appResetConfirm.value !== "RESET" || !appResetPick.value; });
    (async () => {
      try {
        for (const app of (await call("GET", "/api/options")).apps.filter((item) => item.scannable)) {
          appResetPick.append(new Option(app.name, app.id));
        }
      } catch (error) { appResetOut.textContent = "Could not read the applications: " + error.message; }
    })();
    appResetCard.append(controls(appResetPick, appResetConfirm, appResetButton), appResetOut);
    manualCard.append(appResetCard);
