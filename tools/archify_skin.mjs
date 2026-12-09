// Injects the BC presentation skin (dark + Live default) into ops/architecture.html and ops/layer-*.html.
// Run after archify_architecture.mjs and archify_layers.mjs: node tools/archify_skin.mjs. Idempotent.
// Also strips Archify's unused brand-icon license notices from those pages and ops/diagrams/find-prove-fix.svg.
import { readFileSync, writeFileSync, readdirSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dir = join(root, "tools/archify_bc"), font = (w) => readFileSync(join(root, "ui-skin/fonts", w === 400 ? "BCSans-Regular.woff2" : "BCSans-Bold.woff2")).toString("base64");
const css = readFileSync(join(dir, "skin.css"), "utf8").replace("__FONT400__", font(400)).replace("__FONT700__", font(700));
const skin = `<style id="bc-presentation-skin">${css}</style></head>`;
const ops = join(root, "ops");

// Archify's notice lists brand-icon licenses (Simple Icons, OpenAI) for icons these diagrams never render.
// Drop those sections; works on raw SVG text and on the JSON-escaped notice inside HTML (newline is "\n" there).
export const stripIconNotices = (text) => {
  const nl = "(?:\\n|\\\\n)";
  return text
    .replace(new RegExp(`Archify includes optional vector data for third-party brand marks\\.[\\s\\S]*?particular use is permitted\\.`),
      "No third-party brand marks are rendered in these diagrams.")
    .replace(new RegExp(`## Simple Icons${nl}[\\s\\S]*?(?=## JetBrains Mono)`), "");
};
const stripFile = (p) => {
  const t = readFileSync(p, "utf8"), s = stripIconNotices(t);
  if (s !== t) { writeFileSync(p, s); console.log("stripped icon notices", p); }
};

for (const f of readdirSync(ops).filter((n) => n === "architecture.html" || /^layer-.*\.html$/.test(n))) {
  const p = join(ops, f);
  stripFile(p);
  const html = readFileSync(p, "utf8");
  if (html.includes("bc-presentation-skin")) continue;
  writeFileSync(p, html.replace("</head>", () => skin));
  console.log("skinned", f);
}
stripFile(join(ops, "diagrams/find-prove-fix.svg"));
