(() => {
  // Model <select> per connection card: GET lists choices (no quota); change saves via POST. Test then uses the saved model.
  const API = "/api/dev/agent-models";
  const CARDS = { "copilot-check": "copilot", "local-model-check": "local" };
  let token = null;
  const headers = (json) => Object.assign({ Authorization: "Bearer " + token }, json ? { "Content-Type": "application/json" } : {});
  const pickers = [];
  for (const id of Object.keys(CARDS)) {
    const card = document.getElementById(id), select = card && card.querySelector("[data-cc-model]");
    if (select) pickers.push({ agent: CARDS[id], select, status: card.querySelector("[data-cc-model-status]"), actor: card.querySelector("[data-cc-actor]") });
  }
  const option = (choice) => {
    const node = document.createElement("option");
    node.value = choice.id;
    node.textContent = choice.label + (choice.status && choice.status !== "unknown" ? " (" + choice.status + ")" : "");
    return node;
  };
  for (const p of pickers) p.select.disabled = true;
  window.ccToken(10000).then((found) => {
    token = found;
    if (!token) throw new Error("Could not load: no token");
    return fetch(API, { headers: headers(false) });
  }).then((response) => {
    if (!response.ok) throw new Error("GET " + API + " " + response.status);
    return response.json();
  }).then((data) => {
    for (const p of pickers) {
      p.select.disabled = false;
      const info = data[p.agent] || { choices: [] };
      p.select.replaceChildren(...info.choices.map(option));
      p.select.value = info.selected;
      p.select.addEventListener("change", async () => {
        p.select.disabled = true;
        p.status.textContent = "Saving…";
        try {
          const body = { name: (p.actor.value || "").trim() || "dashboard", agent: p.agent, model: p.select.value, confirm: true };
          const response = await fetch(API, { method: "POST", headers: headers(true), body: JSON.stringify(body) });
          if (!response.ok) throw new Error("POST " + response.status);
          p.status.textContent = "Saved. Test connection uses this model.";
        } catch (error) { p.status.textContent = "Not saved: " + (error.message || error); }
        p.select.disabled = false;
      });
    }
  }).catch((error) => { for (const p of pickers) { p.select.disabled = true; p.status.textContent = String(error.message || error); } });
})();
