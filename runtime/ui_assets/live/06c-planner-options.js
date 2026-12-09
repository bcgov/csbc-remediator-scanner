  // Planner dropdown: one entry per agent with its model and a connected mark; falls back to fixed labels.
  const PLANNER_LABELS = {demo: "Demo", copilot: "Copilot (leaves this machine)", local: "Local models (Spark GPU)",
    claude: "Claude (leaves this machine)"};

  function agentLabel(agent) {
    const leaves = agent.planner === "copilot" || agent.planner === "claude" ? ", leaves this machine" : "";
    return (agent.connected ? "\u{1F7E2} " : "\u26AA ") + agent.label + " \u00b7 " + (agent.model || "?") +
      " \u00b7 " + (agent.connected ? "Connected" : "Not connected") + leaves;
  }

  function fillPlanners(planner, options) {
    const agents = Array.isArray(options.agents) ? options.agents : null;
    const byName = new Map((agents || []).map((agent) => [agent.planner, agent]));
    for (const name of options.planners) {
      const agent = byName.get(name), option = new Option(agent ? agentLabel(agent) : PLANNER_LABELS[name] || name, name);
      option.disabled = Boolean(agent) && !agent.connected && name !== "demo";
      planner.append(option);
    }
    planner.selectedIndex = [...planner.options].findIndex((item) => !item.disabled);
  }
