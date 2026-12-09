// Per-task Archify diagram, organised by the layers of docs/brief/diagrams/native/layers-map.candidate.json.
// Usage: node archify_task.mjs <report-folder>   (reads task-diagram.data.json, writes task-diagram.html)
// The boxes come from the SAME records as the light SVG (02c-detail-steps.js trkBoxes); a lane with no
// record shows a red "missing record" box. Never invents data; display only.
import { readFileSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { homedir } from "node:os";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const folder = resolve(process.argv[2]);
const here = dirname(fileURLToPath(import.meta.url));
const ARCHIFY = process.env.ARCHIFY_BIN || join(homedir(), ".agents/skills/archify/bin/archify.mjs");
const data = JSON.parse(readFileSync(join(folder, "task-diagram.data.json"), "utf8"));
const clip = (t, l) => (String(t).length > l ? String(t).slice(0, l - 1) + "\u2026" : String(t));
const src = readFileSync(join(here, "..", "runtime/ui_assets/live/02c-detail-steps.js"), "utf8");
const { lanes, band } = new Function("clip", src + "; return trkBoxes;")(clip)(data, true);

// Same groups and colours as the layers map: people external, four layers frontend, runtime backend, governance bus.
const TYPE = { "People & screens": "external", Identity: "frontend", Workflow: "frontend", Knowledge: "frontend", "Agent runtime": "backend", Capabilities: "frontend", Governance: "messagebus", Operations: "cloud" };
const DOT = { external: "slate", frontend: "cyan", backend: "emerald", messagebus: "amber", database: "violet", cloud: "orange" };
const W = 176, H = 76, GAP = 28, X0 = 60, PITCH = 150;
const components = [], boundaries = [], connections = [], cards = [];
const place = (id, type, box, col, y, tag) => components.push({ id, type, label: clip(box.title, 24), sublabel: clip(box.ev[box.ev.length > 4 ? 3 : 0] || "", 32), tag, pos: [X0 + col * (W + GAP), y], size: [W, H] });

band.forEach((b, i) => place("stage-" + i, "messagebus", { title: b.name, ev: ["stage " + b.state] }, i, 40, b.state));
boundaries.push({ kind: "region", label: "FIND \u2192 PROVE \u2192 FIX", wraps: band.map((_, i) => "stage-" + i), pad: 14 });
band.slice(1).forEach((_, i) => connections.push({ id: "stage-flow-" + i, from: "stage-" + i, to: "stage-" + (i + 1), variant: "emphasis" }));

lanes.forEach((lane, li) => {
  const type = lane.name.startsWith("PROVE") ? "database" : TYPE[lane.name] || "backend", y = 40 + PITCH * (li + 1);
  const ids = lane.boxes.map((box, bi) => {
    const id = `l${li}-b${bi}`, missing = box.state === "error";
    place(id, missing ? "security" : type, box, bi, y, missing ? "missing record" : box.ev.includes("agent-found") ? "agent-found" : box.state === "done" ? lane.edge || "recorded" : box.state);
    return id;
  });
  boundaries.push({ kind: "region", label: lane.name, wraps: ids, pad: 14 });
  connections.push({ id: "down-" + li, from: li ? `l${li - 1}-b0` : "stage-0", to: ids[0], variant: "dashed", fromSide: "bottom", toSide: "top" });
  cards.push({ dot: DOT[type] || "slate", title: lane.name, items: lane.boxes.map((b) => b.title + ": " + b.ev.join(" \u00b7 ")) });
});

const legend = { mode: "all", entries: { external: { label: "People and screens" }, frontend: { label: "Layer record: Identity, Workflow, Knowledge, Capabilities" }, backend: { label: "Agent runtime" }, messagebus: { label: "Governance and stage band" }, database: { label: "PROVE hypothesis" }, cloud: { label: "Operations" }, security: { label: "Missing record (red)" } } };
const meta = { title: "Task " + data.task.id + ": layered evidence", output: "task-diagram.html", locale: "en", quality_profile: "standard", legend };
const work = join(folder, ".archify");
rmSync(work, { recursive: true, force: true });
mkdirSync(work, { recursive: true });
writeFileSync(join(work, "candidate.json"), JSON.stringify({ schema_version: 1, diagram_type: "architecture", meta, components, boundaries, connections, cards }, null, 1));
const run = spawnSync("node", [ARCHIFY, "finalize", "architecture", "candidate.json", "task-diagram.html", "--browser-check", "--out-dir", "."], { cwd: work, encoding: "utf8", env: process.env, timeout: 240000 });
process.stdout.write(run.stdout + run.stderr);
// BC presentation skin: the same <style id="bc-presentation-skin"> block the Overview diagram (find-prove-fix-BC.html) carries before </head>.
const skin = () => {
  const dir = join(here, "archify_bc"), font = (w) => readFileSync(join(here, "..", "ui-skin", "fonts", w === 400 ? "BCSans-Regular.woff2" : "BCSans-Bold.woff2")).toString("base64");
  return `<style id="bc-presentation-skin">` + readFileSync(join(dir, "skin.css"), "utf8").replace("__FONT400__", font(400)).replace("__FONT700__", font(700)) + `</style></head>`;
};
if (run.status === 0) { writeFileSync(join(folder, "task-diagram.html"), readFileSync(join(work, "task-diagram.html"), "utf8").replace("</head>", skin)); rmSync(join(folder, "task-diagram.data.json"), { force: true }); }
process.exit(run.status ?? 1);
