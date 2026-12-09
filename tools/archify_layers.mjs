// One Archify diagram per admin layer, from real config files. Run: node tools/archify_layers.mjs
// (ARCHIFY_CHROME = chromium for the browser check). Output: ops/layer-<name>.html, served at /admin/diagrams/.
import { readFileSync, writeFileSync, mkdtempSync, readdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { tmpdir, homedir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (p) => readFileSync(join(ROOT, p), "utf8"), json = (p) => JSON.parse(read(p));
const tools = json("config/tools.json"), { apps } = json("config/portfolio.json"), versions = json("config/layer-versions.json").layers;
const approvals = [...new Set(tools.tools.flatMap((t) => t.required_approvals || []))];
const tables = [...read("runtime/store_sql.py").matchAll(/CREATE TABLE (?:IF NOT EXISTS )?(\w+)\(/g)].map((m) => m[1]);
const stages = versions.workflow.map((f) => f.path.split("/")[1] || "pipeline").filter((s) => s !== "pipeline");
const kdirs = readdirSync(join(ROOT, "knowledge"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
const base = (n) => n.split("/").pop();

// name -> [title, hub [label, sub], children [type, label, sub]...]
const LAYERS = {
  identity: ["Identity layer", ["Agent identity", "identity/"], versions.identity.map((f) => ["external", base(f.path), `sha256 ${f.sha256.slice(0, 12)}, accepted by ${f.accepted_by}`]).concat([["security", "Limits", `model gets shell: ${tools.rules.model_gets_shell}`]])],
  workflow: ["Workflow layer", ["Pipeline", "CONTEXT.md per stage"], stages.map((s) => ["backend", s, `pipeline/${s}/CONTEXT.md`])],
  knowledge: ["Knowledge layer", ["knowledge/", "published notes"], [...kdirs.map((d) => ["database", `knowledge/${d}/`, "per-app notes and decisions"]), ["database", "index.md", "entry point"], ["database", "research-notes.md", "research notes"]]],
  capabilities: ["Capabilities layer", ["Tool catalog", `${tools.tools.length} tools`], [...tools.tools.map((t) => ["backend", t.id, `tier ${t.tier}, ${t.parser_status}`]), ["cloud", "Portfolio", `${apps.length} apps`]]],
  governance: ["Governance layer (humans only)", ["Approval gate", `${approvals.length} approval kinds`], [...approvals.map((a) => ["security", a, "approved by hand"]), ["external", "Owner", "Approve or Deny"]]],
  database: ["Runtime database", ["Runtime store", "SQLite"], tables.map((t) => ["database", t, "table"])],
};
const dir = mkdtempSync(join(tmpdir(), "layers-")), cli = join(homedir(), ".agents/skills/archify/bin/archify.mjs");
let failed = 0;
for (const [name, [title, hub, kids]] of Object.entries(LAYERS)) {
  const cols = Math.min(kids.length, 4), out = `ops/layer-${name}.html`;
  const components = [{ id: "hub", type: "backend", label: hub[0], sublabel: hub[1], pos: [60 + ((cols - 1) * 330) / 2, 70], size: [240, 64] }];
  kids.forEach(([type, label, sublabel], i) => components.push({ id: `n${i}`, type, label, sublabel, pos: [60 + (i % cols) * 330, 250 + Math.floor(i / cols) * 150], size: [240, 64] }));
  const spec = { schema_version: 1, diagram_type: "architecture", meta: { title: `${title} (generated from config)`, output: out, locale: "en", quality_profile: "standard" },
    components, connections: kids.map((_, i) => ({ id: `hub-n${i}`, from: "hub", to: `n${i}` })), boundaries: [] };
  const file = join(dir, `${name}.json`);
  writeFileSync(file, JSON.stringify(spec));
  let res;
  try { res = execFileSync("node", [cli, "finalize", "architecture", file, join(ROOT, out), "--quality", "standard", "--json", "--out-dir", dir], { cwd: ROOT, env: process.env, encoding: "utf8" }); } catch (e) { res = e.stdout; }
  const r = JSON.parse(res);
  console.log(name, r.ok, (r.diagnostics || []).map((d) => d.message.split("\n")[0]));
  failed += r.ok ? 0 : 1;
}
process.exit(failed ? 1 : 0);
