(() => {
  // Connection cards: GET shows the stored result (no quota); POST runs one real check on click.
  const el = (tag, text) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; return node; };
  const val = (value) => (value === undefined || value === null || value === "" ? "not recorded" : String(value));
  const yn = (value) => (value === undefined ? "" : value ? "yes" : "no");
  const ms = (value) => (value === undefined ? "" : value + " ms");
  const checked = (data) => (data.checked_at || "") + (data.checked_by ? " by " + data.checked_by : "");
  const KINDS = {
    "copilot-check": { api: "/api/dev/copilot-check", what: "Copilot call",
      rows: (data) => [["Version", data.version], ["Binary", data.binary],
        ["GitHub login", data.github_login || "not exposed (" + val(data.github_login_source) + ")"],
        ["Model", data.model], ["Latency", ms(data.latency_ms)], ["Nonce echoed", yn(data.nonce_echoed)], ["Checked", checked(data)]] },
    "local-model-check": { api: "/api/dev/local-model-check", what: "local model call",
      rows: (data) => [["Endpoint", data.endpoint], ["Tunnel up", yn(data.tunnel_up)], ["Model", data.model],
        ["HTTP status", data.http_status], ["Latency", ms(data.latency_ms)], ["Nonce echoed", yn(data.nonce_echoed)],
        ["Error", data.error], ["Checked", checked(data)]] },
  };
  for (const id of Object.keys(KINDS)) { const root = document.getElementById(id); if (root) setup(root, KINDS[id]); }
  function setup(root, kind) {
  const API = kind.api;
  let token = null;
  const badge = root.querySelector("[data-cc-badge]"), out = root.querySelector("[data-cc-result]");
  const button = root.querySelector("[data-cc-test]"), actor = root.querySelector("[data-cc-actor]");
  const LABELS = { connected: ["ok", "Connected"], not_authenticated: ["bad", "Not authenticated"],
    not_installed: ["bad", "Not installed"], tunnel_down: ["bad", "Tunnel down"],
    no_model_loaded: ["bad", "No model loaded"], error: ["bad", "Error"], never_tested: ["neutral", "Never tested"] };
  const call = async (method, body) => {
    const headers = { Authorization: "Bearer " + token };
    if (body) headers["Content-Type"] = "application/json";
    const response = await fetch(API, { method, headers, body: body ? JSON.stringify(body) : undefined });
    if (!response.ok) throw new Error(method + " " + API + " " + response.status);
    return response.json();
  };
  function render(data) {
    const label = LABELS[data.state] || ["bad", "Unknown state"];
    badge.className = "badge " + label[0];
    badge.textContent = label[1];
    out.replaceChildren();
    if (data.state === "never_tested") { out.append(el("p", "No test recorded yet. Press Test connection (one real " + kind.what + ").")); return; }
    const rows = kind.rows(data);
    const list = el("dl");
    for (const [name, value] of rows) list.append(el("dt", name), el("dd", val(value)));
    out.append(list);
    if (data.evidence_path) out.append(el("p", "Evidence file: " + data.evidence_path));
    if (data.state !== "connected" && data.stderr_tail) out.append(el("pre", data.stderr_tail));
  }
  function fail(error) {
    badge.className = "badge bad";
    badge.textContent = "Request failed";
    out.replaceChildren(el("p", String(error.message || error)));
  }
  const wait = (seconds) => new Promise((resolve) => setTimeout(resolve, seconds * 1000));
  async function pollWhileRunning(first) {
    let data = first;
    const started = Date.now();
    while (data.running) {
      const model = data.model ? " (model " + data.model + ")" : "";
      badge.className = "badge neutral";
      badge.textContent = "Testing…" + model + " " + Math.round((Date.now() - started) / 1000) + " s";
      await wait(2);
      data = await call("GET");
    }
    return data;
  }
  async function start() {
    out.replaceChildren(el("p", "Loading…"));
    token = await window.ccToken(10000);
    if (!token) { fail(new Error("Could not load: no token (open the scanner URL)")); button.disabled = true; return; }
    try { render(await pollWhileRunning(await call("GET"))); } catch (error) { fail(new Error("Could not load: " + (error.message || error))); }
  }
  start();
  button.addEventListener("click", async () => {
    button.disabled = true;
    badge.className = "badge neutral";
    badge.textContent = "Testing…";
    try {
      const response = await fetch(API, { method: "POST", headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify({ name: (actor.value || "").trim() || "dashboard" }) });
      if (response.status !== 202 && response.status !== 409) throw new Error("POST " + API + " " + response.status);
      render(await pollWhileRunning(Object.assign({ running: true }, await response.json())));
    } catch (error) { fail(error); }
    button.disabled = false;
  });
  }
})();
