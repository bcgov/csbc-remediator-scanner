import { get, hasToken, ENDPOINTS, NO_TOKEN_MESSAGE } from "./api.js";
import { initTheme } from "./theme.js";
import { initTabs } from "./tabs.js";
import { el, note } from "./dom.js";
import { renderStrip, renderLayerHealth, renderAgents } from "./health.js";
import { renderFiles } from "./files.js";
import { renderPreapprovals } from "./preapprovals.js";
import { renderDiagrams } from "./diagrams.js";
import { renderVerifications } from "./verifications.js";

const OVERVIEW = "Overview";
const VERIFICATIONS = "Verifications";
const GOVERNANCE = "Governance";
const LAYER_TABS = ["Identity", "Workflow", "Knowledge", "Capabilities", GOVERNANCE];
const ERROR_CLASS = "error";
const REFRESH_MS = 10000;

const byId = (id) => document.getElementById(id);
const sameLayer = (tab) => (l) => l.id.toLowerCase() === tab.toLowerCase() || l.title.toLowerCase() === tab.toLowerCase();
const emptyLayer = (tab) => ({ id: tab, title: tab, status: "unknown", checks: [], files: [] });

const panels = initTabs(byId("tabs"), byId("panels"), [OVERVIEW, VERIFICATIONS, ...LAYER_TABS]);
const diagramSlots = {};
Object.entries(panels).forEach(([tab, panel]) => {
  panel.append(el("h2", { text: tab }));
  const content = el("div");
  diagramSlots[tab] = content;
  panel.append(content, renderDiagrams(tab));
});

function fillPanel(tab, nodes) {
  diagramSlots[tab].replaceChildren(...nodes);
}

function showError(error) {
  const message = el("p", { className: ERROR_CLASS, text: error.message, attrs: { role: "alert" } });
  Object.keys(diagramSlots).forEach((tab) => fillPanel(tab, [message.cloneNode(true)]));
}

const isVerification = (a) => a.tool === "verify_candidate";

function waitingNote(count) {
  const message = note(count + " verifications are waiting for your approval.");
  message.classList.add("waiting");
  return message;
}

// A ticked box, a changed name or focus inside a card means the person is working there.
const inUse = () => [...diagramSlots[VERIFICATIONS].querySelectorAll(".card")].some((card) =>
  card.contains(document.activeElement) || card.querySelector("input[type=checkbox]:checked") ||
  [...card.querySelectorAll("input:not([type=checkbox]):not([type=hidden])")].some((input) => input.value !== input.defaultValue));

// Background tick: only the pending verifications, and any problem leaves the screen as it is.
async function refreshPending() {
  if (document.hidden || !hasToken() || inUse() || diagramSlots[VERIFICATIONS].querySelector("." + ERROR_CLASS)) return;
  try {
    const waiting = (await get(ENDPOINTS.PENDING_APPROVALS)).filter(isVerification);
    if (document.hidden || inUse()) return;
    diagramSlots[OVERVIEW].querySelector(".waiting").replaceWith(waitingNote(waiting.length));
    fillPanel(VERIFICATIONS, [renderVerifications(waiting, load)]);
    diagramSlots[VERIFICATIONS].querySelectorAll("input[type=text]").forEach((i) => { i.defaultValue = i.value; });
  } catch (error) { /* keep the current screen */ }
}

async function load() {
  if (!hasToken()) return showError(new Error(NO_TOKEN_MESSAGE));
  try {
    const [health, files, approvals, options, pending] = await Promise.all([
      get(ENDPOINTS.HEALTH), get(ENDPOINTS.LAYERS), get(ENDPOINTS.PREAPPROVALS), get(ENDPOINTS.OPTIONS),
      get(ENDPOINTS.PENDING_APPROVALS)]);
    const waiting = pending.filter(isVerification);
    fillPanel(OVERVIEW, [renderStrip(health), waitingNote(waiting.length),
      renderAgents(health.agents)]);
    fillPanel(VERIFICATIONS, [renderVerifications(waiting, load)]);
    diagramSlots[VERIFICATIONS].querySelectorAll("input[type=text]").forEach((i) => { i.defaultValue = i.value; });
    LAYER_TABS.forEach((tab) => {
      const match = sameLayer(tab);
      const nodes = [
        renderLayerHealth(health.layers.find(match) || emptyLayer(tab)),
        renderFiles(        files.layers.find(match) || emptyLayer(tab), load),
      ];
              if (tab === GOVERNANCE) nodes.push(renderPreapprovals(approvals, options.apps || [], load));
      fillPanel(tab, nodes);
    });
  } catch (error) {
    showError(error);
  }
}

initTheme(byId("theme"));
byId("refresh").addEventListener("click", load);
fillPanel(OVERVIEW, [note("Loading...")]);
load();
setInterval(refreshPending, REFRESH_MS);
