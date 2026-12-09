  const DISCLOSURE_TEXT = " I confirm I am authorized to assess this application. Security checks " +
    "will run against it and the results will be recorded under my name.";
  const NAME_MAX_LENGTH = 64;  // the server enforces the same limit

  function sourceLabel(source) { return source.label + (source.badge ? " (" + source.badge + ")" : ""); }
  function appLabel(app) { const dot = app.live === true ? "\u{1F7E2} " : app.live === false ? "\u26AA " : "";
    return dot + app.name + (app.scannable ? "" : " (not available yet)") + (app.live === false ? " (tunnel down)" : ""); }

  function fillApps(appSelect, apps, sourceId) {
    appSelect.replaceChildren();
    for (const app of apps.filter((item) => item.source === sourceId)) {
      const option = new Option(appLabel(app), app.id);
      option.disabled = !app.scannable || app.live === false;
      appSelect.append(option);
    }
    appSelect.selectedIndex = [...appSelect.options].findIndex((item) => !item.disabled);  // -1 when none is available
  }

  function consentBox(target) {  // one explicit consent per planner whose prompt leaves this machine
    const row = element("label"), box = element("input"); box.type = "checkbox"; row.hidden = true;
    row.append(box, document.createTextNode(" I consent to send this task's goal and graph to " + target + ". They leave this machine."));
    return [row, box];
  }

  function labeled(text, field) {
    const row = element("label", text + " ");
    row.append(field);
    return row;
  }

  async function buildLaunchForm() {
    let options;
    try { options = await call("GET", "/api/options"); } catch (error) {
      launch.append(element("p", "Launch is unavailable: " + error.message, "note"));
      return;
    }
    const head = element("div", undefined, "card-title");
    head.append(element("h3", "Launch a task"));
    const source = element("select");
    for (const item of options.sources) {
      const option = new Option(sourceLabel(item), item.id);
      option.disabled = !item.enabled;
      source.append(option);
    }
    source.selectedIndex = [...source.options].findIndex((item) => !item.disabled);
    const app = element("select");
    const planner = element("select");
    fillPlanners(planner, options);
    const name = element("input");
    name.type = "text"; name.maxLength = NAME_MAX_LENGTH; name.autocomplete = "off";
    name.placeholder = "Your name";
    const disclosureRow = element("label");
    const disclosure = element("input");
    disclosure.type = "checkbox";
    disclosureRow.append(disclosure, document.createTextNode(DISCLOSURE_TEXT));
    const [consentRow, consent] = consentBox("GitHub Copilot");
    const [claudeRow, claudeConsent] = consentBox("Anthropic (Claude CLI login)");
    const result = element("p", "", "note");
    const go = button("Launch", async () => {
      if (!app.value) {
        result.textContent = "Not started: choose an available application.";
        return;
      }
      if (!disclosure.checked || !name.value.trim()) {
        result.textContent = "Not started: accept the disclosure and type your name.";
        return;
      }
      go.disabled = true;
      result.textContent = "Launching...";
      try {
        const made = await call("POST", "/api/tasks", { app_id: app.value, planner: planner.value,
          consent_copilot: consent.checked, consent_claude: claudeConsent.checked,
          executor_name: name.value.trim(), disclosure_accepted: true });
        result.textContent = "Started task " + String(made.id).slice(0, 8) + " (" + made.status + ").";
        picker.dataset.want = made.id;
        disclosure.checked = false;
        consent.checked = false; claudeConsent.checked = false;
        await refresh();
      } catch (error) {
        result.textContent = "Not started: " + error.message;
      }
      go.disabled = false;
    });
    const sync = () => {
      consentRow.hidden = planner.value !== "copilot";
      if (consentRow.hidden) consent.checked = false;
      claudeRow.hidden = planner.value !== "claude"; if (claudeRow.hidden) claudeConsent.checked = false;
    };
    planner.addEventListener("change", sync);
    source.addEventListener("change", () => fillApps(app, options.apps, source.value));
    fillApps(app, options.apps, source.value);
    launch.append(head,
      element("p", "Pick an application. The agent decides which checks to run. Nothing here " +
        "approves a real target.", "note"),
      controls(labeled("Source", source), labeled("Application", app), labeled("Planner", planner),
               name, go),
      disclosureRow, consentRow, claudeRow, result);
  }
