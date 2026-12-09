// Overview top block: KPI cards and activity feed from existing endpoints; items lacking data are static greyed placeholders.
(() => {
  "use strict";
  const host = document.getElementById("overview");
  let token = null;
  try { token = sessionStorage.getItem("csbc-token"); } catch (error) { /* no token: nothing to show */ }
  if (!host || !token) return;
  const ACTIVE = new Set(["queued", "running", "paused", "pausing", "awaiting_approval"]);
  const DECISIONS = /^(agent_why|hypothesis|telemetry|toolrun|pygate|planner_run|remediation|approval_granted)$/;
  const api = async (path) => {
    const response = await fetch(path, { headers: { Authorization: "Bearer " + token } });
    if (!response.ok) throw new Error(path + " " + response.status);
    return response.json();
  };
  const make = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const kpi = (value, label, grey) => {
    const card = make("div", undefined, "stat");
    if (grey) card.style.cssText = "opacity:.55;border-style:dashed";
    card.append(make("div", grey ? "\u2014" : String(value), "n"), make("div", label, "label"));
    if (grey) card.append(make("div", "Not available yet", "note"));
    return card;
  };
  const strip = make("div", undefined, "stat-strip");
  const feed = make("article", undefined, "card");
  const feedList = make("ul");
  const feedTitle = make("div", undefined, "card-title");
  feedTitle.append(make("h3", "Activity feed"));
  feed.append(feedTitle, feedList);
  const oldStats = host.querySelector(".stat-strip");
  const appsCount = (oldStats && oldStats.querySelector(".stat .n") || {}).textContent;
  const wrap = make("div");
  wrap.append(strip, feed);
  const heading = host.querySelector(".section-heading");
  if (heading) heading.after(wrap); else host.prepend(wrap);
  const cache = new Map();
  const detail = (id) => {
    if (!cache.has(id)) cache.set(id, api("/api/tasks/" + encodeURIComponent(id)).catch(() => null));
    return cache.get(id);
  };
  const uniqueConfirmed = async (tasks) => {
    const seen = new Set();
    const rows = await Promise.all(tasks.filter((task) => ((task.verification || {}).confirmed || 0) > 0).map(async (task) => [task, await detail(task.id)]));
    for (const [task, full] of rows) {
      for (const event of (full && full.stage_events) || []) {
        if (event.kind !== "hypothesis") continue;
        let data = {};
        try { data = JSON.parse(event.message); } catch (error) { continue; }
        if (data.status === "confirmed") seen.add((task.app || "") + "|" + (data.subject || data.claim || ""));
      }
    }
    return seen.size;
  };

  async function render() {
    const tasks = await api("/api/tasks");
    const pending = await api("/api/approvals?status=pending");
    const confirmed = await uniqueConfirmed(tasks);
    const newest = tasks.slice().sort((a, b) => (b.created_at || 0) - (a.created_at || 0)).slice(0, 3);
    const details = await Promise.all(newest.map((task) => api("/api/tasks/" + encodeURIComponent(task.id)).catch(() => null)));
    const events = details.flatMap((detail) => (detail && detail.stage_events) || [])
      .filter((event) => DECISIONS.test(event.kind)).sort((a, b) => b.at - a.at).slice(0, 8);
    strip.replaceChildren(
      kpi(tasks.filter((task) => ACTIVE.has(task.status)).length, "active tasks"),
      kpi(confirmed, "unique confirmed findings"),
      kpi(pending.length, "approvals pending"),
      kpi(appsCount || 0, "applications tracked"),
      kpi(0, "Token usage", true), kpi(0, "Traffic", true), kpi(0, "Asset sync", true));
    if (oldStats) oldStats.hidden = true;
    feedList.replaceChildren(...events.map((event) => make("li", new Date(event.at * 1000).toLocaleTimeString() + "  " +
      ((window.csbcStageSentence && window.csbcStageSentence(event.kind, event.message)) || event.kind.replace(/_/g, " ")))));
    if (!events.length) feedList.append(make("li", "No decision events recorded yet.", "note"));
  }
  const tick = () => render().catch(() => {}).finally(() => setTimeout(tick, 5000));
  tick();
})();
