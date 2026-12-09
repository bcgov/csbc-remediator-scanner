import { el, note } from "./dom.js";

const BASE = "/admin/diagrams/";
const SANDBOX = "allow-scripts";
export const HINT = "Interactive: drag the background to pan, scroll to zoom.";

export const DIAGRAMS = Object.freeze({
  Overview: ["architecture", "layer-database"],
  Verifications: ["layer-governance"],
  Identity: ["layer-identity"],
  Workflow: ["layer-workflow"],
  Knowledge: ["layer-knowledge"],
  Capabilities: ["layer-capabilities"],
  Governance: ["layer-governance"],
});

function frame(name) {
  const iframe = el("iframe", {
    attrs: { src: `${BASE}${name}.html?theme=dark`, sandbox: SANDBOX, loading: "lazy", title: name },
  });
  return el("div", {}, [el("h3", { text: name }), note(HINT), iframe]);
}

export const renderDiagrams = (tab) => el("div", {}, (DIAGRAMS[tab] || []).map(frame));
