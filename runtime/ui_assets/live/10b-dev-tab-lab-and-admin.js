    // Launch with a lab container (DEV only: the user screen never shows containers)
    const labCard = card("Launch with a lab container",
      "Raw launch for development: a goal, a fixture and a lab container name. The user screen " +
      "launches from the portfolio instead (config/portfolio.json).");
    const labGoal = element("input");
    labGoal.type = "text"; labGoal.placeholder = "goal"; labGoal.autocomplete = "off";
    const labFixture = element("select");
    for (const name of info.fixtures) labFixture.append(new Option(name, name));
    const labName = element("input");
    labName.type = "text"; labName.placeholder = "lab container"; labName.autocomplete = "off";
    const labOut = output();
    labCard.append(controls(labGoal, labFixture, labName, button("Launch", () => run(labOut, () =>
      call("POST", "/api/tasks", { goal: labGoal.value.trim(), planner: "demo",
        fixture: labFixture.value, lab_container: labName.value.trim() || undefined })))), labOut);

    // Admin web (one panel per architecture layer); the token goes only in the URL fragment
    const adminCard = card("Admin web",
      "A separate page with one panel per layer (Identity, Workflow, Knowledge, Capabilities, " +
      "Governance), where the owner pre-accepts what the engine may use. It opens in a new tab.");
    const adminOpen = button("Open admin web", () =>
      window.open("/admin#token=" + token, "_blank", "noopener"));
    adminCard.append(adminOpen);

