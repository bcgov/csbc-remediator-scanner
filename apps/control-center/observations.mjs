import { constants, lstatSync, openSync, fstatSync, readSync, closeSync, readdirSync } from "node:fs";
import { join } from "node:path";

const ID = /^[a-f0-9]{32}$/;
const APP = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;
const DIGEST = /^[a-f0-9]{64}$/;
const STAGES = new Set(["launcher", "00_discover", "01_triage", "02_spec", "03_plan",
  "04_testdata", "05_patch", "06_recheck", "07_report"]);
const KINDS = new Set(["decision", "action", "tool", "lifecycle"]);
const STATUSES = new Set(["started", "completed", "failed", "blocked", "not-tested", "partial"]);
const EXPECTED_IO = new Set(["ENOENT", "EACCES", "EPERM", "ELOOP"]);
const object = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const timestamp = (value) => typeof value === "string" &&
  /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value) &&
  Number.isFinite(Date.parse(value));

export function localReference(value) {
  return typeof value === "string" && value.length > 0 && value.length <= 512 &&
    /^[A-Za-z0-9_./-]+$/.test(value) &&
    value.split("/").every((part) => part && part !== "." && part !== "..");
}

export function directory(path) {
  const stat = lstatSync(path);
  if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error("unsafe-directory");
}

export function readBounded(path, maxBytes) {
  const info = lstatSync(path);
  if (!info.isFile() || info.isSymbolicLink()) throw new Error("unsafe-file");
  const fd = openSync(path, constants.O_RDONLY | (constants.O_NOFOLLOW || 0) | (constants.O_NONBLOCK || 0));
  try {
    const stat = fstatSync(fd);
    if (!stat.isFile() || stat.size > maxBytes) throw new Error("input-limit-or-type");
    const buffer = Buffer.alloc(maxBytes + 1);
    let length = 0;
    while (length < buffer.length) {
      const count = readSync(fd, buffer, length, buffer.length - length, null);
      if (!count) break;
      length += count;
    }
    if (length > maxBytes) throw new Error("input-limit-or-type");
    return buffer.subarray(0, length).toString("utf8");
  } finally {
    closeSync(fd);
  }
}

function projectEvent(raw, runId, source, line) {
  if (!object(raw) || raw.schema_version !== 1 || raw.run_id !== runId ||
      !timestamp(raw.timestamp) || !STAGES.has(raw.stage) || !KINDS.has(raw.kind) ||
      !STATUSES.has(raw.status) || !localReference(raw.tool)) throw new Error("invalid-event");
  let assessment = null;
  if (raw.assessment !== undefined) {
    const a = raw.assessment;
    if (!object(a) || typeof a.app_id !== "string" || !APP.test(a.app_id) ||
        typeof a.assessment_run_id !== "string" || !ID.test(a.assessment_run_id) ||
        typeof a.context !== "string" ||
        !new RegExp(`^pipeline/00_discover/output/${a.app_id}/${a.assessment_run_id}/r(?:000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})/brief\\.md$`).test(a.context)) {
      throw new Error("invalid-assessment");
    }
    assessment = { app: a.app_id, runId: a.assessment_run_id, context: a.context };
  }
  if (!Array.isArray(raw.evidence) || raw.evidence.length > 8) throw new Error("invalid-evidence");
  const evidence = raw.evidence.map((entry) => {
    if (!object(entry) || !localReference(entry.reference) ||
        (entry.sha256 !== undefined && (typeof entry.sha256 !== "string" || !DIGEST.test(entry.sha256))) ||
        (entry.bytes !== undefined && (!Number.isSafeInteger(entry.bytes) || entry.bytes < 0 || entry.bytes > 1_000_000_000))) {
      throw new Error("invalid-evidence");
    }
    return { reference: entry.reference, sha256: entry.sha256 ?? null, bytes: entry.bytes ?? null };
  });
  const approval = raw.owner_approval;
  if (!object(approval) || !["pending", "approved", "rejected"].includes(approval.status) ||
      (approval.reference !== undefined && !localReference(approval.reference)) ||
      (approval.status !== "pending" && !approval.reference)) throw new Error("invalid-approval");
  return {
    runId, timestamp: raw.timestamp, stage: raw.stage, kind: raw.kind, status: raw.status,
    tool: raw.tool, assessment, evidence,
    approval: { status: approval.status, reference: approval.reference ?? null },
    source, line,
  };
}

export function loadObservations(root, diagnostics) {
  const sessions = [];
  const events = [];
  let recordsRead = 0;
  try {
    directory(join(root, "ops"));
    directory(join(root, "ops", "runs"));
  } catch (error) {
    if (error.code === "ENOENT") return { sessions, events };
    if (!EXPECTED_IO.has(error.code) && error.message !== "unsafe-directory") throw error;
    diagnostics.push("Local run metadata unavailable or unsafe: ops/runs/");
    return { sessions, events };
  }
  let entries;
  try {
    entries = readdirSync(join(root, "ops", "runs"), { withFileTypes: true })
      .filter((entry) => ID.test(entry.name)).sort((a, b) => a.name.localeCompare(b.name));
  } catch (error) {
    if (!EXPECTED_IO.has(error.code)) throw error;
    diagnostics.push("Local run metadata unreadable: ops/runs/");
    return { sessions, events };
  }
  if (entries.length > 200) {
    diagnostics.push("Local run metadata exceeds the 200-session input limit. No sessions were imported.");
    return { sessions, events };
  }
  for (const entry of entries) {
    const source = `ops/runs/${entry.name}`;
    let context;
    try {
      directory(join(root, source));
      context = JSON.parse(readBounded(join(root, source, "context.json"), 8192));
      if (!object(context) || context.schema_version !== 1 || context.run_id !== entry.name ||
          !timestamp(context.created_at) || !localReference(context.provider)) {
        throw new Error("invalid-context");
      }
    } catch (error) {
      if (!(error instanceof SyntaxError) && !EXPECTED_IO.has(error.code) &&
          !["unsafe-directory", "unsafe-file", "input-limit-or-type", "invalid-context"].includes(error.message)) throw error;
      diagnostics.push(`Invalid, unreadable or unsafe session context: ${source}/context.json`);
      continue;
    }
    const session = {
      runId: entry.name, createdAt: context.created_at,
      provider: ["hosted", "local-chat"].includes(context.provider) ? context.provider : "other",
      source: `${source}/context.json`, events: 0,
    };
    sessions.push(session);
    let lines;
    try {
      lines = readBounded(join(root, source, "events.jsonl"), 1024 * 1024).split(/\r?\n/);
    } catch (error) {
      if (!EXPECTED_IO.has(error.code) && !["unsafe-file", "input-limit-or-type"].includes(error.message)) throw error;
      diagnostics.push(`Invalid, unreadable or oversized event log: ${source}/events.jsonl`);
      continue;
    }
    const count = lines.filter((line) => line.trim()).length;
    if (count > 1000 || recordsRead + count > 5000) {
      diagnostics.push(`Event input limit exceeded: ${source}/events.jsonl (1000 per session, 5000 total). Log excluded.`);
      continue;
    }
    recordsRead += count;
    for (const [index, line] of lines.entries()) {
      if (!line.trim()) continue;
      try {
        if (Buffer.byteLength(line) > 8192) throw new Error("invalid-event");
        const event = projectEvent(JSON.parse(line), entry.name, `${source}/events.jsonl`, index + 1);
        events.push(event);
        session.events++;
      } catch (error) {
        if (!(error instanceof SyntaxError) && ![
          "invalid-event", "invalid-assessment", "invalid-evidence", "invalid-approval",
        ].includes(error.message)) throw error;
        diagnostics.push(`Invalid event excluded: ${source}/events.jsonl line ${index + 1}.`);
      }
    }
  }
  return { sessions, events };
}
