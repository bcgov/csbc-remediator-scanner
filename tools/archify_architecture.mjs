// Architecture by layers, generated from config/portfolio.json and config/tools.json with Archify.
// Run: node tools/archify_architecture.mjs   (ARCHIFY_CHROME = chromium for the browser check)
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { tmpdir, homedir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const cfg = (name) => JSON.parse(readFileSync(join(ROOT, "config", name), "utf8"));
const { apps } = cfg("portfolio.json"), tools = cfg("tools.json");
const oc = apps.filter((a) => a.mode === "oc_tunnel"), lab = apps.filter((a) => a.source === "local_docker");
const toolIds = tools.tools.map((t) => t.id);
const approvals = [...new Set(tools.tools.flatMap((t) => t.required_approvals || []))];
const W = 240, H = 64, GAP = 90, ROW = 190;

// [layer title, [[id, type, label, sublabel]...]]: one row per layer, top to bottom.
const LAYERS = [
  ["1 Identity", [["ident", "external", "Agent identity", "identity/AGENTS.md + MANIFESTO.md"], ["roles", "security", "Roles and limits", `model gets shell: ${tools.rules.model_gets_shell}; free-form args: ${tools.rules.free_form_args}`]]],
  ["2 Workflow", [["engine", "backend", "Engine", "plan, act, observe"], ["rule", "security", "Rule: no finish", "while tool signals lack a verdict"], ["hyp", "backend", "Agent-found hypotheses", "proposed by the agent, then verified"], ["fix", "backend", "FIND -> PROVE -> FIX", "PR in example-org/api-demo"]]],
  ["3 Knowledge", [["know", "database", "knowledge/", "published notes"], ["garage", "database", "Garage 2.0 refutation", "CORS recipe: Origin in, Allow-Origin out"], ["db", "database", "Runtime database", "tasks, events, reports"]]],
  ["4 Capabilities", [["tools", "backend", `Tool catalog (${toolIds.length})`, toolIds.join(", ")], ["gates", "security", "Toolbox gates", "Rust gate + Python gate"], ["port", "cloud", `Portfolio (${apps.length} apps)`, `${lab.length} lab apps + ${oc.length} OpenShift apps`], ["tunnel", "cloud", "Local tunnel", `oc port-forward, ${oc.length} apps`]]],
  ["5 Governance (humans only)", [["gate", "security", "Approval gate", `${approvals.length} approval kinds`], ["single", "security", "Single-use approval", "hashed scope, 10 min fresh"], ["human", "external", "Owner", "Approve or Deny by hand"]]],
  ["6 Operations and evidence", [["retest", "backend", "Fixed lab copy", "Garage retest after the PR fix"], ["task", "database", "Per-task diagram", "Archify, saved with each report"], ["dash", "frontend", "Control Center + admin", "same diagram, ops/architecture.html"]]],
];
const LINKS = [["ident", "engine", "guides"], ["engine", "rule", "checked by"], ["engine", "hyp", "explores"], ["hyp", "fix", "FIND"], ["engine", "know", "reads"], ["garage", "hyp", "refutes"],
  ["engine", "tools", "asks for"], ["tools", "gates", "validated by"], ["tools", "gate", "needs"], ["gate", "human", "pending click"], ["human", "single", "approves"],
  ["port", "tunnel", "OpenShift"], ["tools", "port", "scans"], ["fix", "retest", "PROVE then FIX"], ["retest", "garage", "retest"], ["engine", "task", "records"], ["task", "dash", "evidence"]];

const widest = Math.max(...LAYERS.map(([, n]) => n.length));
const components = [], boundaries = [];
LAYERS.forEach(([title, nodes], row) => {
  const x0 = 60 + ((widest - nodes.length) * (W + GAP)) / 2;
  nodes.forEach(([id, type, label, sublabel], i) =>
    components.push({ id, type, label, sublabel, pos: [x0 + i * (W + GAP), 70 + row * ROW], size: [W, H] }));
  boundaries.push({ kind: "region", label: title, wraps: nodes.map((n) => n[0]), pad: 16 });
});
const connections = LINKS.map(([from, to, label]) => ({ id: `${from}-${to}`, from, to }));
const spec = { schema_version: 1, diagram_type: "architecture",
  meta: { title: "CSBC Remediator Scanner architecture by layers (generated from config)", output: "ops/architecture.html", locale: "en", quality_profile: "standard" },
  components, boundaries, connections,
  cards: [{ dot: "amber", title: "Flow", items: ["FIND -> PROVE -> FIX: PR in example-org/api-demo, fixed lab copy, Garage retest."] }] };

const dir = mkdtempSync(join(tmpdir(), "arch-")), file = join(dir, "candidate.json");
writeFileSync(file, JSON.stringify(spec, null, 2));
const cli = join(homedir(), ".agents/skills/archify/bin/archify.mjs");
let out;
try { out = execFileSync("node", [cli, "finalize", "architecture", file, join(ROOT, "ops/architecture.html"), "--quality", "standard", "--json", "--out-dir", dir],
  { cwd: ROOT, env: process.env, encoding: "utf8" }); } catch (e) { out = e.stdout; }
const r = JSON.parse(out);
console.log(r.gates, (r.diagnostics || []).map((d) => d.message.split("\n")[0]));
process.exit(r.ok ? 0 : 1);
