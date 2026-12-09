  async function startDev() {
    if (!token) return;
    let info;
    try { info = await call("GET", "/api/dev/info"); } catch (error) { return; }
    pendingKey = ""; // redraw approval cards so they show the DEV-only rows

    const link = document.createElement("a");
    link.href = "#dev";
    link.dataset.view = "dev";
    link.append(element("span", "99", "nav-index"), document.createTextNode("DEV"));
    document.querySelector('nav[aria-label="Dashboard views"]').append(link);

    const dev = document.createElement("section");
    dev.id = "dev";
    dev.hidden = true;
    dev.setAttribute("aria-labelledby", "dev-title");
    const intro = element("div", undefined, "section-heading");
    const introText = element("div");
    const h2 = element("h2", "99 DEV");
    h2.id = "dev-title";
    h2.tabIndex = -1;
    introText.append(h2, element("p",
      "Developer tools for the local engine. Server started with --dev. Every action works " +
      "only on this engine's own data directory. Nothing here touches git, GitHub, the lab " +
      "container or any target.", "note"));
    intro.append(introText);
    dev.append(intro);

    // Server info
    const infoCard = card("Server info", "Where the engine keeps its data and how much it holds.");
    const infoOut = output();
    const refreshInfo = () => run(infoOut, () => call("GET", "/api/dev/info"));
    infoCard.append(button("Refresh info", refreshInfo), infoOut);

    // Seed
    const seedCard = card("Seed demo tasks",
      "Runs the transparent demo planner on a fixture. Local only; nothing leaves the machine.");
    const fixture = element("select");
    for (const name of info.fixtures) fixture.append(new Option(name, name));
    const count = element("select");
    for (const n of [1, 2, 3]) count.append(new Option(n + " task(s)", String(n)));
    const seedOut = output();
    seedCard.append(controls(fixture, count, button("Seed", async () => {
      await run(seedOut, () => call("POST", "/api/dev/seed",
        { fixture: fixture.value, count: Number(count.value) }));
      refresh();
      refreshInfo();
    })), seedOut);

    // Connection (read-only)
    const connCard = card("Check connection",
      "Read-only status of the local pieces. It restarts nothing and opens no network call.");
    const connOut = output();
    connCard.append(button("Check", () => run(connOut, () => call("GET", "/api/dev/connection"))),
      connOut);

    // Verification subject (repository + issue Garage records are built for)
    const subjectCard = card("Verification subject",
      "The repository and issue come from CSBC_REPOSITORY and CSBC_ISSUE in the engine's " +
      "environment. This switch starts OFF; while it is off, or a value is missing, no " +
      "verification is prepared. It approves nothing: the human approval stays separate.");
    const subjectOut = output();
    const subjectSwitch = document.createElement("input");
    subjectSwitch.type = "checkbox";
    subjectSwitch.id = "dev-subject-switch";
    const subjectLabel = element("label", "Allow verification with this subject");
    subjectLabel.htmlFor = "dev-subject-switch";
    const refreshSubject = () => run(subjectOut, async () => {
      const state = await call("GET", "/api/dev/subject");
      subjectSwitch.checked = state.enabled === true;
      return state;
    });
    subjectSwitch.addEventListener("change", async () => {
      await run(subjectOut, () => call("POST", "/api/dev/subject", { enabled: subjectSwitch.checked }));
      refreshSubject();
    });
    subjectCard.append(controls(subjectSwitch, subjectLabel), subjectOut);
    refreshSubject();

