#!/usr/bin/env node
// Agent Control Center — static dashboard generator.
//
// Zero dependencies. Node built-ins only. No network calls.
// Reads only files this repo already tracks: ops/run-log.md,
// governance/change-log.md, app indexes, optional asset/lesson registries and allowlisted
// metadata from local ops/runs/ contexts/events (never evidence bodies).
// Does not invent a metric none of those files can measure today
// (see ops/README.md, "Rule").
//
// Usage: node apps/control-center/generate.mjs > ops/dashboard.html

import { readFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { createHash } from "node:crypto";
import { join, dirname, resolve, posix } from "node:path";
import { fileURLToPath } from "node:url";
import { loadObservations, localReference, directory, readBounded } from "./observations.mjs";

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, "..", "..");

function readMarkdown(root, relPath, diagnostics) {
  const file = join(root, relPath);
  if (!existsSync(file)) {
    diagnostics.push(`Missing input: ${relPath}`);
    return "";
  }
  try {
    const markdown = readFileSync(file, "utf8");
    if (!markdown.trim()) diagnostics.push(`Empty input: ${relPath}`);
    return markdown;
  } catch (error) {
    if (error.code === "ENOENT") {
      diagnostics.push(`Missing input: ${relPath}`);
      return "";
    }
    if (error.code !== "EACCES" && error.code !== "EPERM") throw error;
    diagnostics.push(`Unreadable input: ${relPath}`);
    return "";
  }
}

function parseTable(md, label, diagnostics, requiredHeaders, exact = false) {
  const lines = md.split(/\r?\n/);
  const isTableLine = (line) => /^\s*\|/.test(line);
  const start = lines.findIndex(isTableLine);
  if (start === -1) {
    diagnostics.push(`Missing Markdown table: ${label}`);
    return [];
  }

  const tableLines = [];
  for (let i = start; i < lines.length && isTableLine(lines[i]); i++) {
    tableLines.push({ text: lines[i].trim(), number: i + 1 });
  }
  const cellsOf = (line) => line.replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
  if (tableLines.length < 2) {
    diagnostics.push(`Malformed Markdown table: ${label} (header or separator missing)`);
    return [];
  }

  const header = cellsOf(tableLines[0].text);
  const separator = cellsOf(tableLines[1].text);
  const isSeparator = (cell) => /^:?-{3,}:?$/.test(cell);
  if (!header.length || separator.length !== header.length || !separator.every(isSeparator)) {
    diagnostics.push(`Malformed Markdown table: ${label} (invalid header separator)`);
    return [];
  }
  if (new Set(header).size !== header.length || header.some((cell) => !cell) ||
      requiredHeaders.some((alternatives) => !alternatives.some((name) => header.includes(name)))) {
    diagnostics.push(`Malformed Markdown table: ${label} (missing required or duplicate column headers)`);
    return [];
  }
  if (exact && header.length !== requiredHeaders.length) {
    diagnostics.push(`Malformed Markdown table: ${label} (unexpected column headers)`);
    return [];
  }

  const rows = [];
  for (const line of tableLines.slice(2)) {
    const cells = cellsOf(line.text);
    if (cells.length !== header.length) {
      diagnostics.push(`Malformed Markdown table: ${label} (row ${line.number} has ${cells.length} cells; expected ${header.length})`);
      continue;
    }
    const row = {};
    header.forEach((h, idx) => (row[h] = cells[idx]));
    rows.push(row);
  }
  return rows;
}

function findSection(md, title) {
  const lines = md.split(/\r?\n/);
  const heading = new RegExp(`^(#{1,6})\\s+${title}\\s*#*\\s*$`, "i");
  const start = lines.findIndex((line) => heading.test(line));
  if (start === -1) return null;

  const level = lines[start].match(/^#+/)[0].length;
  const end = lines.findIndex((line, index) => {
    if (index <= start) return false;
    const nextHeading = line.match(/^(#{1,6})\s+/);
    return nextHeading && nextHeading[1].length <= level;
  });
  return (end === -1 ? lines.slice(start + 1) : lines.slice(start + 1, end)).join("\n");
}

// ---- ops/run-log.md ----
function parseRunLog(md, diagnostics) {
  const sections = md.split(/(?=^##\s+)/m).filter((s) => /^## Run\b/.test(s));
  if (!sections.length && md.trim()) diagnostics.push("Missing run sections: ops/run-log.md");
  return sections.map((s) => {
    const headerLine = s.split("\n")[0].replace(/^##\s*/, "").trim();
    const app = headerLine.match(/app=([^\s]+)/)?.[1] ?? "n/a";
    const stage = headerLine.match(/stage=([^\s(]+)/)?.[1] ?? null;
    const finding = headerLine.match(/finding=([^(]+?)(?:\s*\(|$)/)?.[1]?.trim() ?? null;
    const result = headerLine.match(/result:\s*([^)]+)\)/)?.[1]?.trim() ?? null;
    const stages = parseTable(s, `run ${headerLine}`, diagnostics, [["Stage", "Step"], ["Start"], ["End"], ["Duration"], ["Tokens"]]);
    return { headerLine, app, stage, finding, result, stages };
  });
}

// ---- governance/change-log.md ----
function parseChangeLog(md, diagnostics) {
  const section = findSection(md, "Change log");
  if (!section) diagnostics.push("Missing section: governance/change-log.md — Change log");
  const rows = section ? parseTable(section, "governance/change-log.md — Change log", diagnostics, [["Date"], ["File"], ["Repeated problem it fixes"], ["State"], ["Reviewer"]]) : [];
  const counts = { suggested: 0, approved: 0, rejected: 0, published: 0 };
  for (const r of rows) {
    const state = (r.State || "").toLowerCase();
    if (Object.hasOwn(counts, state)) counts[state]++;
    else diagnostics.push(`Unknown governance state: ${r.State || "(empty)"} — governance/change-log.md`);
  }
  return { rows, counts };
}

// ---- knowledge/apps/<app>/index.md ----
function parseAppIndex(md, app, diagnostics) {
  const owner = md.match(/^Owner who merges:[ \t]*([^\r\n]*)/m)?.[1]?.trim() || "not named";
  const fork = md.match(/^Fork[^\n]*:\s*(.+)$/m)?.[1]?.trim() ?? "not recorded";
  const residuals = md.match(/Known residuals:\s*(.+)/)?.[1]?.trim() ?? "(none recorded)";
  const findingSection = findSection(md, "Finding status");
  if (!findingSection) diagnostics.push(`Missing section: knowledge/apps/${app}/index.md — Finding status`);
  const findings = findingSection
    ? parseTable(findingSection, `knowledge/apps/${app}/index.md — Finding status`, diagnostics, [["ID"], ["Result"]])
    : [];
  return { owner, fork, residuals, findings };
}

function loadApps(root, diagnostics) {
  const dir = join(root, "knowledge", "apps");
  if (!existsSync(dir)) {
    diagnostics.push("Missing input directory: knowledge/apps/");
    return [];
  }
  return readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isDirectory())
    .map((d) => d.name)
    .sort()
    .map((app) => {
      const md = readMarkdown(root, `knowledge/apps/${app}/index.md`, diagnostics);
      return { app, ...parseAppIndex(md, app, diagnostics) };
    });
}

function observationDate(value) {
  if (!/^\d{4}-\d\d-\d\d(?:T\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d))?$/.test(value) ||
      !Number.isFinite(Date.parse(value))) return false;
  const day = new Date(value.slice(0, 10));
  return Number.isFinite(day.valueOf()) && day.toISOString().slice(0, 10) === value.slice(0, 10);
}

function loadAppKnowledge(root, app, kind, diagnostics) {
  const assets = kind === "assets";
  const base = `knowledge/apps/${app}`;
  const source = `${base}/${assets ? "assets.md" : "lessons/index.md"}`;
  let md;
  try {
    for (const dir of ["knowledge", "knowledge/apps", base, ...(!assets ? [`${base}/lessons`] : [])]) {
      directory(join(root, dir));
    }
    md = readBounded(join(root, source), 65536);
  } catch (error) {
    if (error.code === "ENOENT") return [];
    if (!["EACCES", "EPERM", "ELOOP"].includes(error.code) &&
        !["unsafe-directory", "unsafe-file", "input-limit-or-type"].includes(error.message)) throw error;
    diagnostics.push(`Knowledge index unreadable, unsafe or oversized: ${source}`);
    return [];
  }
  const front = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/.exec(md);
  const fields = front?.[1].split(/\r?\n/).filter((line) => line.trim()).map((line) =>
    /^(type|schema_version|app_id):[ \t]*("[^"]*"|'[^']*'|[^"'#\r\n]+?)[ \t]*$/.exec(line));
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(app) || !fields || fields.length !== 3 ||
      fields.some((field) => !field) || new Set(fields.map((field) => field[1])).size !== 3) {
    diagnostics.push(`Invalid Knowledge index header: ${source}`);
    return [];
  }
  const meta = Object.fromEntries(fields.map((field) => [field[1], field[2].replace(/^(["'])(.*)\1$/, "$2")]));
  if (meta.type !== (assets ? "app-asset-index" : "app-lesson-index") ||
      meta.schema_version !== "1" || meta.app_id !== app) {
    diagnostics.push(`Knowledge index schema or app identity mismatch: ${source}`);
    return [];
  }
  const headers = assets
    ? ["Asset ID", "Kind", "Component", "Technology / version", "Observed at", "Status", "Evidence", "SHA-256", "Limits"]
    : ["Lesson ID", "Status", "Applies to", "Lesson file", "Evidence", "SHA-256", "Review decision"];
  const section = findSection(md, assets ? "Assets" : "Lessons");
  if (section === null) {
    diagnostics.push(`Missing Knowledge index section: ${source}`);
    return [];
  }
  const rows = parseTable(section, source, diagnostics, headers.map((header) => [header]), true);
  if (rows.length > 200) {
    diagnostics.push(`Knowledge index exceeds the 200-row limit; index excluded: ${source}`);
    return [];
  }
  const idField = assets ? "Asset ID" : "Lesson ID";
  const ids = new Map();
  for (const row of rows) ids.set(row[idField], (ids.get(row[idField]) || 0) + 1);
  return rows.filter((row, index) => {
    const id = row[idField];
    const common = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(id) && ids.get(id) === 1 &&
      Object.values(row).every((value) => value.length <= 512 && !/[\u0000-\u001f\u007f]/.test(value)) &&
      localReference(row.Evidence) && /^(?:pipeline|knowledge)\//.test(row.Evidence) &&
      (!row["SHA-256"] || /^[a-f0-9]{64}$/.test(row["SHA-256"]));
    const valid = common && (assets
      ? ["application", "service", "endpoint", "container", "host", "domain"].includes(row.Kind) &&
        row.Component && row.Limits && observationDate(row["Observed at"]) &&
        ["observed", "historical", "unconfirmed"].includes(row.Status)
      : ["candidate", "reviewed", "rejected", "retired"].includes(row.Status) &&
        row["Applies to"] && row["Lesson file"] === `lessons/${id}.md` &&
        (row.Status !== "reviewed" || row["Review decision"]) &&
        (!row["Review decision"] || (localReference(row["Review decision"]) &&
          row["Review decision"].startsWith("knowledge/decisions/"))));
    if (!valid) diagnostics.push(`Invalid or duplicate Knowledge row ${index + 1} excluded: ${source}`);
    return valid;
  }).map((row) => ({ ...row, app, source }));
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function resultBadge(result) {
  const r = (result || "").toLowerCase();
  const cls = r === "fixed" ? "ok" : r === "partial" ? "warn" : r === "not-fixed" ? "bad" : r === "accepted-gap" ? "gap" : "neutral";
  return `<span class="badge ${cls}">${esc(result || "n/a")}</span>`;
}

function sourceLink(relPath, label = relPath) {
  const href = `../${relPath.split("/").map(encodeURIComponent).join("/")}`;
  return `<a href="${esc(href)}">${esc(label)}</a>`;
}

function findingRecord(id, app) {
  const match = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(id);
  if (!match) return { label: id, path: null };
  const base = `knowledge/apps/${app}/`;
  const path = posix.normalize(base + match[2]);
  // Only an app-local Markdown document can be linked from an untrusted ID.
  if (!match[2].startsWith("/") && !/[\\:#?%]/.test(match[2]) &&
      path.startsWith(base) && path.endsWith(".md")) {
    return { label: match[1], path };
  }
  return { label: match[1], path: null };
}

function findingLabel(id, app) {
  const record = findingRecord(id, app);
  return record.path ? sourceLink(record.path, record.label) : esc(record.label);
}

function referenceLink(reference) {
  return localReference(reference) && /^(?:pipeline|knowledge|ops|evaluation|tools)\//.test(reference)
    ? sourceLink(reference) : esc(reference);
}

function eventReferencesFinding(event, finding) {
  if (event.assessment?.app !== finding.app) return false;
  const record = findingRecord(finding.ID, finding.app);
  return event.evidence.some(({ reference }) => {
    if (record.path && reference === record.path) return true;
    const parts = reference.split("/");
    return parts[0] === "pipeline" &&
      ["02_spec", "03_plan", "04_testdata", "05_patch", "06_recheck"].includes(parts[1]) &&
      parts[2] === "output" && parts[3] === finding.app && parts[4] === event.assessment.runId &&
      parts[5] === "findings" && parts[6] === record.label &&
      /^r(?:000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})$/.test(parts[7]) &&
      parts.length > 8;
  });
}

// Per-task layered diagrams saved next to each report by the engine (runtime/task_diagram.py): end-to-end evidence.
function taskDiagramBlocks() {
  const dir = join(ROOT, "ops", "reports");
  const ids = existsSync(dir) ? readdirSync(dir).filter((id) => /^[0-9a-f]{32}$/.test(id) && existsSync(join(dir, id, "task-diagram.html")))
    .sort((a, b) => statSync(join(dir, b, "task-diagram.html")).mtimeMs - statSync(join(dir, a, "task-diagram.html")).mtimeMs) : [];
  if (!ids.length) return '<p class="note">No saved task diagrams yet: one is written next to each report when a task ends.</p>';
  return ids.map((id, n) => `<details class="archify-map"${n ? "" : " open"}><summary>Task diagram by layers · task ${esc(id.slice(0, 8))}</summary>
    ${n < 5 ? `<iframe sandbox="allow-scripts" title="Task diagram ${esc(id)}" data-task-diagram="${id}" loading="lazy"></iframe>` : ""}
    <p class="note"><a data-task-diagram-link href="/task-diagram/${id}">Open full task diagram</a></p></details>`).join("");
}

function distribution(findings) {
  const counts = new Map();
  for (const finding of findings) {
    const result = finding.Result.toLowerCase() || "n/a";
    counts.set(result, (counts.get(result) || 0) + 1);
  }
  return [...counts];
}

function table(caption, headers, rows, empty) {
  return `<div class="table-wrap" tabindex="0" role="region" aria-label="${esc(caption)}">
    <table><caption>${esc(caption)}</caption>
    <thead><tr>${headers.map((header) => `<th scope="col">${esc(header)}</th>`).join("")}</tr></thead>
    <tbody>${rows || `<tr><td colspan="${headers.length}" class="empty">${esc(empty)}</td></tr>`}</tbody>
    </table></div>`;
}

function filters(id, apps = null, results = null) {
  const options = (values) => [...new Set(values)].sort().map((value) =>
    `<option value="${esc(value)}">${esc(value || "n/a")}</option>`).join("");
  return `<div class="filters enhanced-only">
    <label for="${id}-search">Search records<input type="search" id="${id}-search" placeholder="Search this view" autocomplete="off"></label>
    ${apps ? `<label for="${id}-app">Application<select id="${id}-app" data-app-filter><option value="">All applications</option>${options(apps)}</select></label>` : ""}
    ${results ? `<label for="${id}-result">Recorded result<select id="${id}-result" data-result-filter><option value="">All results</option>${options(results)}</select></label>` : ""}
    <button type="button" data-clear>Clear filters</button>
    </div>`;
}

function recordCount(count) {
  return `<p class="count" data-count role="status" aria-live="polite">${count} records</p>`;
}

const noMatches = '<p class="empty filter-empty" hidden>No matching records. Clear the filters to see all records.</p>';

function heading(id, title, note) {
  return `<div class="section-heading page-header"><div><h2 id="${id}-title" tabindex="-1">${esc(title)}</h2><p class="note">${note}</p></div></div>`;
}

export function generateDashboard(root = ROOT, generatedAt = new Date().toISOString()) {
  const diagnostics = [];
  const runs = parseRunLog(readMarkdown(root, "ops/run-log.md", diagnostics), diagnostics);
  const changeLog = parseChangeLog(readMarkdown(root, "governance/change-log.md", diagnostics), diagnostics);
  const apps = loadApps(root, diagnostics);
  const assets = apps.flatMap(({ app }) => loadAppKnowledge(root, app, "assets", diagnostics));
  const lessons = apps.flatMap(({ app }) => loadAppKnowledge(root, app, "lessons", diagnostics));
  const observations = loadObservations(root, diagnostics);
  const findings = apps.flatMap((app) => app.findings.map((finding) => ({ ...finding, app: app.app })));
  const appsMissingOwner = apps.filter((app) => /not named/i.test(app.owner));
  const findingsByResult = distribution(findings);
  // HTML parsers normalize CRLF before checking inline CSP hashes.
  const asset = (name) => readFileSync(join(__dirname, name), "utf8").replace(/\r\n?/g, "\n");
  const skinDir = join(__dirname, "..", "..", "ui-skin");
  const skin = ["tokens", "layout", "controls", "tables"]
    .map((name) => readFileSync(join(skinDir, `${name}.css`), "utf8").replace(/\r\n?/g, "\n")).join("");
  const css = skin + asset("dashboard.css");
  const script = asset("dashboard.js") + "\n" + asset("cc-token.js") + "\n" + asset("connections.js") + "\n" + asset("model-picker.js") + "\n" + asset("task-diagrams.js");
  const hash = (text) => createHash("sha256").update(text).digest("base64");
  const svgFile = join(ROOT, "ops", "diagrams", "find-prove-fix.svg");
  const howSvg = existsSync(svgFile)
    ? readFileSync(svgFile, "utf8").replace(/\r\n?/g, "\n").replace(/<script\b[\s\S]*?<\/script\s*>/gi, "").replace(/\sstyle\s*=\s*("[^"]*"|'[^']*')/gi, "").trim().replace(/<svg\b([^>]*)>/i, (m, attrs) => (/\sdata-theme\s*=/i.test(attrs) ? m : `<svg${attrs} data-theme="dark">`))
    : "";
  const webmFile = join(ROOT, "ops", "diagrams", "find-prove-fix.webm");
  const howMedia = (svg) => {
    const poster = `data:image/svg+xml;base64,${Buffer.from(svg, "utf8").toString("base64")}`;
    return existsSync(webmFile)
      ? `<video class="how-it-works-img" autoplay loop muted playsinline poster="${poster}" src="data:video/webm;base64,${readFileSync(webmFile).toString("base64")}" aria-label="How it works animation"></video>`
      : `<img class="how-it-works-img" alt="How it works: Find, Prove, Fix" src="${poster}">`;
  };
  const howCard = howSvg ? `<section class="card how-it-works how-it-works-svg"><h3>How it works</h3><p class="note">Find. Prove. Fix. Every step needs a record; people approve, accept and merge.</p>${howMedia(howSvg)}</section>` : "";
  const csp = `default-src 'none'; script-src 'sha256-${hash(script)}'; style-src 'sha256-${hash(css)}'; connect-src 'self'; img-src data:; media-src data:; font-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'`;

  const findingRows = findings.map((finding) => `<tr data-record data-app="${esc(finding.app)}" data-result="${esc(finding.Result.toLowerCase() || "n/a")}">
    <td class="mono">${findingLabel(finding.ID, finding.app)}</td>
    <td>${esc(finding.app)}</td>
    <td>${resultBadge(finding.Result)}</td>
    <td><details><summary>Record details<span class="mono"> · ${esc(finding.ID.replace(/\]\(.*$/, "]"))}</span></summary>
      <div class="record-detail"><p>${esc(finding.Notes || "No notes recorded.")}</p>
      <p class="note">This is the recorded status, not a new verification or owner acceptance.</p>
      <span class="source">${sourceLink(`knowledge/apps/${finding.app}/index.md`, "Source: application index")}</span></div>
    </details></td></tr>`).join("\n");

  const missionRows = runs.map((run) => {
    const stages = run.stages.length ? `<ol class="timeline">${run.stages.map((stage) => `<li>
      <strong>${esc(stage.Stage || stage.Step || "")} (${esc(stage.Duration || "n/a")}, tokens: ${esc(stage.Tokens || "n/a")})</strong>
      <span>Start: ${esc(stage.Start || "n/a")} · End: ${esc(stage.End || "n/a")}</span>
      </li>`).join("")}</ol>` : "<p>(no stage table parsed)</p>";
    return `<tr data-record data-app="${esc(run.app)}">
      <td><details><summary>${esc(run.headerLine)}</summary>
        <div class="record-detail"><p class="note">Recorded rows in source order. No stage transition or acceptance is inferred.</p>
        ${stages}<span class="source">${sourceLink("ops/run-log.md", "Source: run log")}</span></div></details></td>
      <td>${esc(run.app)}</td><td>${esc(run.finding || run.stage || "n/a")}</td>
      <td>${resultBadge(run.result)}</td><td>${run.stages.length} recorded</td></tr>`;
  }).join("\n");

  const knowledgeRows = apps.map((app) => {
    const counts = distribution(app.findings).map(([result, count]) => `${resultBadge(result)} ×${count}`).join(" ") ||
      "(no findings tracked yet)";
    const ownerFlag = /not named/i.test(app.owner) ? ' <span class="badge bad">BLOCKED — no owner</span>' : "";
    return `<tr data-record data-app="${esc(app.app)}"><td>${sourceLink(`knowledge/apps/${app.app}/index.md`, app.app)}</td>
      <td>${esc(app.owner)}${ownerFlag}</td><td>${esc(app.fork)}</td>
      <td>${esc(app.residuals)}</td><td>${counts}</td></tr>`;
  }).join("\n");

  const knowledgeEvidence = (row) => `<p>Primary evidence: ${referenceLink(row.Evidence)}</p>
    <p class="mono">Recorded SHA-256: ${esc(row["SHA-256"] || "not measured")}</p>
    <span class="source">${sourceLink(row.source, "Source: Knowledge registry")}</span>`;
  const assetRows = assets.map((row) => `<tr data-record data-app="${esc(row.app)}">
    <td class="mono">${esc(row["Asset ID"])}<span class="source">${esc(row.app)}</span></td>
    <td>${esc(row.Component)}<span class="source">Kind: ${esc(row.Kind)}</span>
      <span class="source">Technology / version: ${esc(row["Technology / version"] || "not recorded")}</span></td>
    <td>${resultBadge(row.Status)}<span class="source">Observed at: ${esc(row["Observed at"])}</span></td>
    <td><details><summary>Evidence and limits</summary><div class="record-detail">
      ${knowledgeEvidence(row)}<p>${esc(row.Limits)}</p>
    </div></details></td></tr>`).join("\n");
  const lessonRows = lessons.map((row) => `<tr data-record data-app="${esc(row.app)}">
    <td>${sourceLink(`knowledge/apps/${row.app}/${row["Lesson file"]}`, row["Lesson ID"])}
      <span class="source">${esc(row.app)}</span></td>
    <td>${resultBadge(row.Status)}<span class="source">Reported review state; not activated.</span></td>
    <td>${esc(row["Applies to"])}</td>
    <td><details><summary>Evidence and review references</summary><div class="record-detail">
      ${knowledgeEvidence(row)}<p>Review decision (recorded):
      ${row["Review decision"] ? referenceLink(row["Review decision"]) : "not recorded"}</p>
    </div></details></td></tr>`).join("\n");

  const changeRows = changeLog.rows.map((row) => {
    const state = row.State.toLowerCase();
    const cls = ["approved", "published"].includes(state) ? "ok" : state === "rejected" ? "bad" : "neutral";
    return `<tr data-record><td>${esc(row.Date)}</td><td>${esc(row.File)}</td>
      <td>${esc(row["Repeated problem it fixes"])}</td>
      <td><span class="badge ${cls}">${esc(row.State)}</span></td><td>${esc(row.Reviewer)}</td></tr>`;
  }).join("\n");

  const providerName = (provider) => provider === "hosted" ? "Hosted Copilot CLI" :
    provider === "local-chat" ? "Local chat (no tool execution)" : "Other / unrecognized provider";
  const sessionRows = observations.sessions.map((session) => `<tr data-record>
    <td class="mono">${esc(session.runId)}</td><td>${providerName(session.provider)}</td>
    <td>${esc(session.createdAt)}</td><td>${session.events}</td>
    <td>${sourceLink(session.source, "Session context")}<span class="source">Historical record; not a current connection.</span></td></tr>`).join("\n");

  const warningPanel = diagnostics.length
    ? `<aside class="diagnostics" role="status"><strong>Dashboard data warnings (${diagnostics.length})</strong>
      <p>These records can be incomplete. Invalid table rows are excluded.</p>
      <details><summary>Show source diagnostics</summary><ul>${diagnostics.map((warning) => `<li>${esc(warning)}</li>`).join("")}</ul></details></aside>`
    : "";
  const views = [["overview", "Overview"], ["findings", "Findings"], ["mission", "Mission Control"],
    ["evidence", "Evidence & Tests"], ["connections", "Agents & Connections"],
    ["knowledge", "Knowledge Health"], ["governance", "Governance Metrics"]];
  const icon = (d) => `<svg class="nav-icon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const icons = { overview: '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>', findings: '<path d="M12 3 3 20h18z"/><path d="M12 10v4M12 17v.5"/>', mission: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>', evidence: '<path d="M6 3h9l3 3v15H6z"/><path d="M9 13l2 2 4-4"/>', connections: '<circle cx="6" cy="12" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M9 11l6-4M9 13l6 4"/>', knowledge: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/>', governance: '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/>' };
  const navLink = (id) => { const i = views.findIndex((v) => v[0] === id); return `<a href="#${id}" data-view="${id}">${icon(icons[id])}<span class="nav-index" aria-hidden="true">0${i + 1}</span>${views[i][1]}</a>`; };
  const navSections = [["Functions", ["overview", "findings", "mission", "evidence"]], ["System", ["connections", "knowledge", "governance"]]];
  const stat = (value, label, view) => `<div class="stat"><div class="n"><a href="#${view}">${value}</a></div><div class="label">${label}</div></div>`;

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="${esc(csp)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CSBC Remediator Scanner — Find. Prove. Fix.</title>
<style>${css}</style>
</head>
<body>
<a href="#main" class="skip-link">Skip to content</a>
<div class="shell">
<aside class="sidebar">
  <div class="brand"><strong>CSBC Remediator Scanner</strong><small>Find. Prove. Fix.</small></div>
  <nav aria-label="Dashboard views">${navSections.map(([title, ids]) => `<div class="nav-section"><p class="nav-section-title">${title}</p>${ids.map((id) => navLink(id)).join("")}</div>`).join("")}</nav>
  <div class="sidebar-note"><span class="badge neutral">Read-only snapshot</span><p>No scanner execution.<br>No approvals or stage transitions.</p></div>
</aside>
<div class="workspace">
<header class="topbar">
  <div><p class="eyebrow">Operations workspace</p><h1>CSBC Remediator Scanner <span class="tagline">Find. Prove. Fix.</span></h1>
    <p class="snapshot">Generated <time>${esc(generatedAt)}</time> · Local data · Not live</p></div>
  <div class="actions enhanced-only"><button type="button" id="theme">Light theme</button><button type="button" id="print">Print / Save PDF</button></div>
</header>
<main id="main" tabindex="-1">
${warningPanel}
<noscript><p class="footnote">JavaScript is off. All records are visible below. Search and filters need JavaScript.</p></noscript>
<section id="overview" aria-labelledby="overview-title">
  ${heading("overview", "Assessment overview", "Recorded data from this repository. Historical records are not a current assessment or a production-readiness claim.")}
  <div class="stat-strip">
    ${stat(apps.length, "applications tracked", "knowledge")}
    ${stat(runs.length, "run sections logged", "mission")}
    ${stat(findings.length, "finding records", "findings")}
    ${stat(appsMissingOwner.length, "apps blocked (no owner)", "knowledge")}
  </div>
  ${howCard}
  <div class="grid">
    <article class="card"><div class="card-title"><h3>Recorded finding outcomes</h3><a href="#findings">View records</a></div>
      <p class="note">Labels come from app indexes. They do not measure severity, scan coverage or confirmed vulnerabilities.</p>
      <ul class="distribution">${findingsByResult.map(([result, count]) => `<li>${resultBadge(result)}<strong>${count}</strong></li>`).join("") || "<li>No findings tracked yet.</li>"}</ul>
    </article>
    <article class="card"><div class="card-title"><h3>Data boundaries</h3><span class="badge neutral">Local only</span></div>
      <ul>
        <li>This file sends no network requests and contains no remote assets.</li>
        <li>Sources are run tables, app indexes, optional asset/lesson registries, the governance change log and allowlisted local run metadata.</li>
        <li>Missing measurements stay unavailable. No readiness score or cost estimate is generated.</li>
        <li>Permissions, owner acceptance and stage verification remain separate.</li>
      </ul>
    </article>
    <article class="card"><h3>Source records</h3><ul>
      <li>${sourceLink("ops/run-log.md")} — run and stage measurements.</li>
      <li>${sourceLink("knowledge/apps/", "knowledge/apps/<app>/index.md")} — ownership and finding status.</li>
      <li>${sourceLink("governance/change-log.md")} — instruction-change review states, not target permissions.</li>
    </ul></article>
    <article class="card"><h3>Coverage limits</h3><p class="note">Summary tables and bounded local run metadata are available.
    Evidence bodies, benchmark answers, private provider configuration and target traffic are not loaded.
    Endpoint coverage and verified test verdicts are not inferred.</p>
    <a href="#evidence">Inspect evidence references</a>
    </article>
  </div>
  <p class="footnote">Re-run the generator to refresh this snapshot. Source links work when this file stays at ops/dashboard.html.
    This file contains local application metadata. Do not publish it without review.</p>
</section>
<section id="findings" aria-labelledby="findings-title">
  ${heading("findings", "Findings", "Review the recorded result and notes. Expand a row for its source. Unknown statuses keep their original label.")}
  ${filters("findings", findings.map((finding) => finding.app), findings.map((finding) => finding.Result.toLowerCase() || "n/a"))}
  ${recordCount(findings.length)}
  ${table("Finding records from application indexes", ["Finding", "Application", "Recorded result", "Details / provenance"], findingRows, "No finding records in application indexes.")}
  ${noMatches}
</section>
<section id="mission" aria-labelledby="mission-title">
  ${heading("mission", "Mission Control", 'One row per run section in ops/run-log.md, in file order. Expand a run to see its recorded stage rows. "n/a" means not recorded.')}
  ${filters("mission", runs.map((run) => run.app))}
  ${recordCount(runs.length)}
  ${table("Run history and recorded stages", ["Run / recorded stages", "Application", "Finding / stage", "Recorded result", "Stage rows"], missionRows, "No runs parsed from ops/run-log.md.")}
  ${noMatches}
</section>
<section id="evidence" aria-labelledby="evidence-title">
  ${heading("evidence", "Evidence & Tests", "Inspect finding references and reported activity. These maps show explicit links, not a claim that a test passed, a finding is fixed or a human accepted it.")}
  ${filters("evidence", [...findings.map((finding) => finding.app), ...observations.events.map((event) => event.assessment?.app || "unbound")])}
  ${recordCount(findings.length + observations.events.length)}
  ${taskDiagramBlocks()}
  ${noMatches}
  <p class="footnote">Launcher session IDs and assessment run IDs are distinct.
    A finding link requires the exact app plus a referenced finding record or canonical artifact path from the same assessment run.
    No relationship is guessed from a matching finding ID, timestamp or stage name.</p>
</section>
<section id="connections" aria-labelledby="connections-title">
  ${heading("connections", "Agents & Connections", "Live connections the scanner agents use. Each card runs one real check when you press its button.")}
  <div class="grid">
    <article class="card" id="copilot-check"><div class="card-title"><h3>Hosted Copilot CLI</h3><span class="badge neutral" data-cc-badge>Loading…</span></div>
      <p>Runs the interactive agent through the installed Copilot CLI. Tool use remains subject to workflow and governance gates.</p>
      <div data-cc-result><p>Loading the last stored result…</p></div>
      <p><label>Model <select data-cc-model><option>Loading…</option></select></label> <span class="note" data-cc-model-status></span></p>
      <p><label>Name <input type="text" data-cc-actor value="dashboard" maxlength="64"></label> <button type="button" data-cc-test>Test connection</button></p>
      <p class="note">The button makes one real Copilot call and uses quota. Connected means exit code 0 and the random nonce echoed back.</p>
      ${sourceLink("tools/README.md", "Capability reference")}
    </article>
    <article class="card" id="local-model-check"><div class="card-title"><h3>Local models (Spark GPU)</h3><span class="badge neutral" data-cc-badge>Loading…</span></div>
      <p>Local models on the Spark GPU server. The scanner agent uses them to plan and run scans. Not a chat.</p>
      <div data-cc-result><p>Loading the last stored result…</p></div>
      <p><label>Model <select data-cc-model><option>Loading…</option></select></label> <span class="note" data-cc-model-status></span></p>
      <p><label>Name <input type="text" data-cc-actor value="dashboard" maxlength="64"></label> <button type="button" data-cc-test>Test connection</button></p>
      <p class="note">The button makes one real call to the selected model. Connected means HTTP 200 and the random nonce echoed back.</p>
      ${sourceLink("config/README.md", "Local provider setup guide")}
    </article>
  </div>
  <p class="footnote">Connecting other agents requires an agreed result format and permission boundary; no other connection is activated by this page.</p>
  <h3 class="subheading">Recorded provider sessions</h3>
  ${filters("connections")}
  ${recordCount(observations.sessions.length)}
  ${table("Historical provider session inventory", ["Session ID", "Provider", "Created (recorded)", "Imported events", "Source"], sessionRows, "No local provider sessions recorded. Availability has not been tested.")}
  ${noMatches}
</section>
<section id="knowledge" aria-labelledby="knowledge-title">
  ${heading("knowledge", "Knowledge Health", "App indexes and optional asset/lesson registries. A missing owner blocks new findings. No app record is treated as current permission.")}
  ${filters("knowledge", apps.map((app) => app.app))}
  ${recordCount(apps.length + assets.length + lessons.length)}
  ${table("Application ownership and finding summaries", ["Application / source", "Owner", "Fork (recorded)", "Known residuals", "Findings by result"], knowledgeRows, "No apps found under knowledge/apps/.")}
  <h3 class="subheading">Asset observations</h3>
  <p class="note">An observation is not current availability, scan coverage or authorization.</p>
  ${table("App-scoped asset observations", ["Asset / application", "Component / technology", "Recorded observation", "Evidence / limits"], assetRows, "No asset observations are registered in the optional indexes. This does not mean no assets exist.")}
  <h3 class="subheading">Lesson registry</h3>
  <p class="note">Candidates remain proposals. No lesson is selected, injected or activated by this dashboard.
    Review claims, evidence existence and digests are not verified; lesson and evidence bodies are not loaded.</p>
  ${table("App-scoped lesson review records", ["Lesson / application", "Reported status", "Applicability", "Evidence / review"], lessonRows, "No lessons are registered in the optional indexes. This does not mean no useful lessons exist.")}
  ${noMatches}
</section>
<section id="governance" aria-labelledby="governance-title">
  ${heading("governance", "Governance Metrics", "Instruction-change states from governance/change-log.md. These counts do not grant approval to test a target or accept a finding.")}
  <div class="stat-strip">${Object.entries(changeLog.counts).map(([state, count]) => stat(count, state, "governance")).join("")}</div>
  ${filters("governance")}
  ${recordCount(changeLog.rows.length)}
  ${table("Governance change log", ["Date", "File", "Repeated problem it fixes", "State", "Reviewer"], changeRows, "No rows parsed from governance/change-log.md.")}
  ${noMatches}
</section>
</main>
<footer>Not tracked yet (see ops/README.md): task completion rate, cost tracking, average execution time,
readiness score, skill usage. This dashboard never estimates a missing value.</footer>
</div></div>
<script>${script}</script>
</body>
</html>
`;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.stdout.write(generateDashboard());
}
