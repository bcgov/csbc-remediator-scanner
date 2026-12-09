import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync, symlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";

import { generateDashboard } from "../apps/control-center/generate.mjs";
import { loadObservations } from "../apps/control-center/observations.mjs";

function withFixture(run) {
  const root = mkdtempSync(join(tmpdir(), "control-center-"));
  try {
    run(root);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

function write(root, relPath, contents) {
  const file = join(root, relPath);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, contents, "utf8");
}

function expectContains(value, expected) {
  assert.ok(value.includes(expected), `Expected output to contain: ${expected}`);
}

function completeFixture(root) {
  write(root, "ops/run-log.md", `# Run log

## Run 2026-11-03 app=sample finding=F-1 (result: fixed)
| Stage | Start | End | Duration | Tokens |
|---|---|---|---|---|
| 00_discover | start | end | 5 min | 10 |

| Secret | Value |
|---|---|
| WRONG-RUN-TABLE | should not be parsed |

## Run 2026-11-04 app=second stage=01_triage
| Stage | Start | End | Duration | Tokens |
|---|---|---|---|---|
| 01_triage | start | end | 2 min | 4 |
`);
  write(root, "governance/change-log.md", `# Change log

| Date | File | Repeated problem it fixes | State | Reviewer |
|---|---|---|---|---|
| 2026-11-03 | rules.md | example | rejected | reviewer |

## Other data
| State | Note |
|---|---|
| published | unrelated |
`);
  write(root, "knowledge/apps/sample/index.md", `# sample
Owner who merges: owner
Fork: example/fork
Known residuals: none

## Finding status
| ID | Result | Notes |
|---|---|---|
| F-1 | fixed | example |

## Other data
| ID | Result |
|---|---|
| WRONG-APP-TABLE | not-fixed |
`);
}

test("parses only the first table in each source section", () => {
  withFixture((root) => {
    completeFixture(root);
    const html = generateDashboard(root, "2026-11-04T00:00:00Z");

    expectContains(html, "00_discover (5 min, tokens: 10)");
    expectContains(html, "01_triage (2 min, tokens: 4)");
    expectContains(html, "fixed</span> ×1");
    expectContains(html, "rejected");
    assert.ok(!/WRONG-RUN-TABLE|WRONG-APP-TABLE|unrelated/.test(html));
    assert.ok(!html.includes("Dashboard data warnings"));
  });
});

test("shows visible warnings and excludes malformed table rows", () => {
  withFixture((root) => {
    write(root, "ops/run-log.md", `## Run 2026-11-03 app=sample
| Stage | Start | End | Duration | Tokens |
|---|---|---|---|---|
| incomplete-stage | only-two |
`);
    write(root, "governance/change-log.md", `# Change log
| Date | State |
| invalid | divider |
| 2026-11-03 | published |
`);
    write(root, "knowledge/apps/sample/index.md", `# sample
Owner who merges: owner
## Finding status
| ID | Result | Notes |
|---|---|---|
| incomplete-finding | fixed |
`);

    const html = generateDashboard(root, "2026-11-04T00:00:00Z");

    expectContains(html, "Dashboard data warnings");
    expectContains(html, "has 2 cells; expected 5");
    expectContains(html, "invalid header separator");
    expectContains(html, "has 2 cells; expected 3");
    assert.ok(!/incomplete-stage|incomplete-finding/.test(html));
  });
});

test("warns when required source files or sections are missing", () => {
  withFixture((root) => {
    const html = generateDashboard(root, "2026-11-04T00:00:00Z");

    expectContains(html, "Missing input: ops/run-log.md");
    expectContains(html, "Missing input: governance/change-log.md");
    expectContains(html, "Missing input directory: knowledge/apps/");
  });

  withFixture((root) => {
    mkdirSync(join(root, "knowledge", "apps", "sample"), { recursive: true });

    const html = generateDashboard(root, "2026-11-04T00:00:00Z");

    expectContains(html, "Missing input: knowledge/apps/sample/index.md");
    expectContains(html, "Missing section: knowledge/apps/sample/index.md — Finding status");
  });
});

test("supports Step tables and optional trailing pipes without mixing sections", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "ops/run-log.md", [
      "# Run log",
      "## Run 2026-11-04 app=sample",
      "## Notes",
      "| Stage | Start | End | Duration | Tokens |",
      "|---|---|---|---|---|",
      "| WRONG-SECTION | start | end | 1 min | 5 |",
      "",
      "## Run 2026-11-05 app=second",
      "| Step | Start | End | Duration | Tokens",
      "|---|---|---|---|---",
      "| local-check | start | end | 3 min | not available",
    ].join("\n"));

    const html = generateDashboard(root);
    expectContains(html, "local-check (3 min, tokens: not available)");
    expectContains(html, "Missing Markdown table: run Run 2026-11-04 app=sample");
    assert.ok(!html.includes("WRONG-SECTION"));
  });
});

test("rejects unexpected schemas and duplicate headers", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "knowledge/apps/sample/index.md", [
      "# sample",
      "Owner who merges: owner",
      "## Finding status",
      "| ID | Notes |",
      "|---|---|",
      "| WRONG-SCHEMA | fixed |",
    ].join("\n"));
    write(root, "ops/run-log.md", [
      "## Run 2026-11-04 app=sample",
      "| Stage | Start | End | Duration | Tokens | Tokens |",
      "|---|---|---|---|---|---|",
      "| WRONG-DUPLICATE | start | end | 1 min | 5 | 100 |",
    ].join("\n"));
    const html = generateDashboard(root);
    expectContains(html, "missing required or duplicate column headers");
    assert.ok(!/WRONG-SCHEMA|WRONG-DUPLICATE/.test(html));
  });
});

test("renders finding details and local provenance without treating the result as acceptance", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "knowledge/apps/sample/index.md", `# sample
Owner who merges: owner
## Finding status
| ID | Result | Notes |
|---|---|---|
| [F-1](discovered/F-1.md) | patched, PR open | Recheck pending; evidence in the stage output. |
| F-2 | inconclusive | No complete observation. |
`);
    const html = generateDashboard(root);
    expectContains(html, 'href="../knowledge/apps/sample/discovered/F-1.md">F-1</a>');
    expectContains(html, "Recheck pending; evidence in the stage output.");
    expectContains(html, "This is the recorded status, not a new verification or owner acceptance.");
    expectContains(html, 'data-result="patched, pr open"');
    expectContains(html, '<option value="inconclusive">inconclusive</option>');
    expectContains(html, "Start: start · End: end");
    expectContains(html, 'href="../ops/run-log.md"');
    assert.ok(!html.includes('class="badge ok">patched'));
  });
});

test("embeds the UI assets with matching CSP hashes and no inline handlers", () => {
  withFixture((root) => {
    completeFixture(root);
    const html = generateDashboard(root);
    for (const [tag, directive] of [["script", "script-src"], ["style", "style-src"]]) {
      const contents = html.match(new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`))[1];
      assert.ok(!contents.includes("\r"), `${tag} must use the browser's normalized line endings`);
      const digest = createHash("sha256").update(contents).digest("base64");
      expectContains(html, `${directive} &#39;sha256-${digest}&#39;`);
    }
    expectContains(html, "default-src &#39;none&#39;");
    expectContains(html, 'aria-label="Dashboard views"');
    assert.ok(!/<(?:script|link|img)\b[^>]+(?:src|href)=/i.test(html));
    assert.ok(!/\bon(?:click|load|error)=/i.test(html));
  });
});

test("escapes untrusted record data in text and filter attributes", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "knowledge/apps/sample/index.md", `# sample
Owner who merges: <img src=x onerror=alert(1)>
## Finding status
| ID | Result | Notes |
|---|---|---|
| F-1 | odd" data-injected="true | </script><script>alert(1)</script> & more |
`);
    const html = generateDashboard(root);
    expectContains(html, 'data-result="odd&quot; data-injected=&quot;true"');
    expectContains(html, "&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt; &amp; more");
    expectContains(html, "&lt;img src=x onerror=alert(1)&gt;");
    assert.equal((html.match(/<script>/g) || []).length, 1);
    assert.ok(!html.includes('<img src=x'));
    assert.ok(!html.includes('"odd" data-injected='));
  });
});

test("does not turn remote or escaping finding links into navigation", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "knowledge/apps/sample/index.md", `# sample
Owner who merges: owner
## Finding status
| ID | Result | Notes |
|---|---|---|
| [REMOTE](https://example.invalid/evil.md) | n/a | example |
| [TRAVERSAL](../../../outside.md) | n/a | example |
| [ENCODED](%2e%2e/outside.md) | n/a | example |
| [WINDOWS](..\\outside.md) | n/a | example |
| [LOCAL](discovered/good file.md) | n/a | example |
`);
    const html = generateDashboard(root);
    assert.ok(!/href="[^"]*(?:evil\.md|outside\.md)/.test(html));
    expectContains(html, 'href="../knowledge/apps/sample/discovered/good%20file.md">LOCAL</a>');
  });
});

test("an empty owner does not inherit the next metadata line", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "knowledge/apps/sample/index.md", `# sample
Owner who merges:
Fork: example/fork
## Finding status
| ID | Result |
|---|---|
`);
    const html = generateDashboard(root);
    expectContains(html, 'not named <span class="badge bad">BLOCKED — no owner</span>');
  });
});

test("unknown governance states are visible warnings, not approved counts", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "governance/change-log.md", `# Change log
| Date | File | Repeated problem it fixes | State | Reviewer |
|---|---|---|---|---|
| 2026-11-03 | rules.md | example | __proto__ | reviewer |
`);
    const html = generateDashboard(root);
    expectContains(html, "Unknown governance state: __proto__");
    expectContains(html, '<span class="badge neutral">__proto__</span>');
    // The page embeds base64 fonts, which can contain "NaN" by chance.
    assert.ok(!html.replace(/data:[^"')\s]+/g, "").includes("NaN"));
  });
});

function knowledgeFixture(root, assetRows = [], lessonRows = [], app = "sample") {
  for (const [file, template, rows] of [
    ["assets.md", "_ASSETS-TEMPLATE.md", assetRows],
    ["lessons/index.md", "_LESSONS-INDEX-TEMPLATE.md", lessonRows],
  ]) {
    const markdown = readFileSync(new URL(`../knowledge/apps/${template}`, import.meta.url), "utf8")
      .replaceAll("<app-id>", app)
      .replace(/^(\|(?:---\|)+)\r?$/m, (separator) => `${separator}\n${rows.join("\n")}`);
    write(root, `knowledge/apps/${app}/${file}`, markdown);
  }
}

const ASSET_ROW = "| ASSET-1 | service | Gateway <example> | Node 22 | 2026-11-16 | observed | pipeline/00_discover/output/sample/asset.md | | Recorded observation only. |";
const LESSON_ROW = "| LESSON-1 | candidate | Gateway / Node 22 | lessons/LESSON-1.md | pipeline/06_recheck/output/sample/lesson.md | | |";

test("renders optional Knowledge registries from the templates without loading bodies or activating lessons", () => {
  withFixture((root) => {
    completeFixture(root);
    knowledgeFixture(root, [ASSET_ROW], [
      LESSON_ROW,
      LESSON_ROW.replaceAll("LESSON-1", "LESSON-2").replace("| candidate |", "| reviewed |")
        .replace("| | |", `| ${"c".repeat(64)} | knowledge/decisions/example.md |`),
    ]);
    write(root, "knowledge/apps/sample/lessons/LESSON-1.md", "PRIVATE_LESSON_BODY");
    write(root, "pipeline/00_discover/output/sample/asset.md", "PRIVATE_ASSET_EVIDENCE_BODY");
    write(root, "knowledge/decisions/example.md", "PRIVATE_REVIEW_BODY");

    const html = generateDashboard(root);
    expectContains(html, "Gateway &lt;example&gt;");
    expectContains(html, "Technology / version: Node 22");
    expectContains(html, 'href="../knowledge/apps/sample/assets.md"');
    expectContains(html, 'href="../knowledge/apps/sample/lessons/LESSON-1.md">LESSON-1</a>');
    expectContains(html, 'href="../knowledge/decisions/example.md"');
    expectContains(html, '<span class="badge neutral">candidate</span>');
    expectContains(html, '<span class="badge neutral">reviewed</span>');
    expectContains(html, "Recorded SHA-256: not measured");
    expectContains(html, "Recorded SHA-256: " + "c".repeat(64));
    expectContains(html, "No lesson is selected, injected or activated");
    expectContains(html, 'id="knowledge-app" data-app-filter');
    assert.ok(!html.includes("Dashboard data warnings"));
    assert.ok(!/PRIVATE_(?:LESSON_BODY|ASSET_EVIDENCE_BODY|REVIEW_BODY)/.test(html));
  });
});

test("excludes malformed and duplicate Knowledge rows without hiding valid observations", () => {
  withFixture((root) => {
    completeFixture(root);
    knowledgeFixture(root, [
      ASSET_ROW,
      ASSET_ROW.replace("ASSET-1", "BAD-DATE").replace("2026-11-16", "2026-02-31"),
      ASSET_ROW.replace("ASSET-1", "BAD-KIND").replace("| service |", "| scanner |"),
      ASSET_ROW.replace("ASSET-1", "BAD-SOURCE").replace("pipeline/00_discover/output/sample/asset.md", "https://example.invalid"),
      ASSET_ROW.replace("ASSET-1", "DUPLICATE"),
      ASSET_ROW.replace("ASSET-1", "DUPLICATE"),
    ], [
      LESSON_ROW,
      LESSON_ROW.replaceAll("LESSON-1", "BAD-REVIEW").replace("| candidate |", "| reviewed |"),
      LESSON_ROW.replaceAll("LESSON-1", "BAD-PATH").replace("lessons/BAD-PATH.md", "../outside.md"),
      LESSON_ROW.replaceAll("LESSON-1", "BAD-HASH").replace("| | |", `| ${"C".repeat(64)} | |`),
    ]);
    const html = generateDashboard(root);
    expectContains(html, "ASSET-1");
    expectContains(html, "LESSON-1");
    expectContains(html, "Invalid or duplicate Knowledge row");
    assert.ok(!/BAD-(?:DATE|KIND|SOURCE|REVIEW|PATH|HASH)|DUPLICATE/.test(html));
  });
});

test("rejects foreign app headers, unsupported schemas and unexpected Knowledge columns", () => {
  for (const change of [
    (md) => md.replace('app_id: "sample"', 'app_id: "other"'),
    (md) => md.replace("schema_version: 1", "schema_version: 2"),
    (md) => md.replace("type: app-asset-index", "type: app-asset-index\napp_id: sample"),
    (md) => md.replace("| Limits |", "| Limits | Private |").replace("|---|---|---|---|---|---|---|---|---|",
      "|---|---|---|---|---|---|---|---|---|---|"),
  ]) {
    withFixture((root) => {
      completeFixture(root);
      knowledgeFixture(root, [ASSET_ROW]);
      const file = join(root, "knowledge/apps/sample/assets.md");
      writeFileSync(file, change(readFileSync(file, "utf8")));
      const html = generateDashboard(root);
      expectContains(html, "Dashboard data warnings");
      assert.ok(!html.includes("ASSET-1"));
    });
  }
});

test("Knowledge IDs are scoped to each application and timezone observations remain metadata", () => {
  withFixture((root) => {
    completeFixture(root);
    write(root, "knowledge/apps/second/index.md", "# second\nOwner who merges: owner\n## Finding status\n| ID | Result |\n|---|---|\n");
    knowledgeFixture(root, [ASSET_ROW]);
    knowledgeFixture(root, [ASSET_ROW.replace("2026-11-16", "2026-11-16T00:15:00+14:00")], [], "second");
    const html = generateDashboard(root);
    assert.equal((html.match(/>ASSET-1</g) || []).length, 2);
    expectContains(html, "Observed at: 2026-11-16T00:15:00+14:00");
    expectContains(html, 'href="../knowledge/apps/second/assets.md"');
    assert.ok(!html.includes("Dashboard data warnings"));
  });
});

test("oversized Knowledge indexes and excessive row counts are excluded rather than sampled", () => {
  for (const excessiveRows of [false, true]) {
    withFixture((root) => {
      completeFixture(root);
      if (excessiveRows) {
        knowledgeFixture(root, Array.from({ length: 201 }, (_, index) =>
          ASSET_ROW.replace("ASSET-1", `ASSET-${index}`)));
      } else {
        knowledgeFixture(root);
        write(root, "knowledge/apps/sample/assets.md", "x".repeat(65537));
      }
      const html = generateDashboard(root);
      expectContains(html, "Dashboard data warnings");
      assert.ok(!html.includes('class="mono">ASSET-'));
    });
  }
});

test("rejects symbolic-link Knowledge files and lesson directories", { skip: process.platform === "win32" }, () => {
  withFixture((root) => {
    completeFixture(root);
    knowledgeFixture(root, [ASSET_ROW], [LESSON_ROW]);
    const base = join(root, "knowledge/apps/sample");
    rmSync(join(base, "assets.md"));
    write(root, "private-assets.md", "PRIVATE_LINKED_ASSETS");
    symlinkSync(join(root, "private-assets.md"), join(base, "assets.md"));
    rmSync(join(base, "lessons"), { recursive: true });
    write(root, "elsewhere/index.md", "PRIVATE_LINKED_LESSONS");
    symlinkSync(join(root, "elsewhere"), join(base, "lessons"));
    const html = generateDashboard(root);
    expectContains(html, "Knowledge index unreadable, unsafe or oversized");
    assert.ok(!/PRIVATE_LINKED_(?:ASSETS|LESSONS)/.test(html));
  });
});

const SESSION = "a".repeat(32);
const ASSESSMENT = "b".repeat(32);
function eventFixture(overrides = {}) {
  return {
    schema_version: 1, run_id: SESSION, timestamp: "2026-11-16T19:00:00+00:00",
    kind: "tool", stage: "06_recheck", status: "completed", tool: "verifier",
    assessment: {
      app_id: "sample", assessment_run_id: ASSESSMENT,
      context: `pipeline/00_discover/output/sample/${ASSESSMENT}/r0001/brief.md`,
    },
    owner_approval: { status: "pending" },
    evidence: [{
      reference: `pipeline/06_recheck/output/sample/${ASSESSMENT}/findings/F-1/r0001/evidence/check.json`,
      sha256: "c".repeat(64), bytes: 42,
    }],
    ...overrides,
  };
}

function sessionFixture(root, events = [eventFixture()], context = {}) {
  const dir = `ops/runs/${SESSION}`;
  write(root, `${dir}/context.json`, JSON.stringify({
    schema_version: 1, run_id: SESSION, provider: "hosted",
    created_at: "2026-11-16T18:00:00Z", ...context,
  }));
  write(root, `${dir}/events.jsonl`, events.map((event) => JSON.stringify(event)).join("\n") + "\n");
}

// Skipped: the finding reference-map diagrams were replaced by per-task diagrams; rewrite against the current Evidence & Tests view.
test("evidence diagrams use explicit app/run references, not a completed event as a test verdict", { skip: "stale: reference-map UI was replaced by task diagrams" }, () => {
  withFixture((root) => {
    completeFixture(root);
    sessionFixture(root);
    const diagnostics = [];
    const data = loadObservations(root, diagnostics);
    assert.deepEqual(diagnostics, []);
    assert.equal(data.sessions[0].provider, "hosted");
    assert.equal(data.events[0].assessment.runId, ASSESSMENT);
    const html = generateDashboard(root);
    expectContains(html, "Finding reference map · F-1");
    expectContains(html, "Recorded events linked to this finding: 1.");
    expectContains(html, "Recorded SHA-256: " + "c".repeat(64));
    expectContains(html, "A completed event is not a passed test or a fixed finding.");
    expectContains(html, "Identity/signature not verified by this dashboard.");
    expectContains(html, "Connection controls and external-agent imports are not enabled.");
  });
});

test("does not export event free text, HTTP data, private configuration or evidence bodies", () => {
  withFixture((root) => {
    completeFixture(root);
    sessionFixture(root, [eventFixture({
      summary: "PRIVATE_SUMMARY", parameters: { secret: "PRIVATE_PARAMETER" },
      error: "PRIVATE_ERROR", limits: "PRIVATE_LIMIT", request_fragment: { body: "PRIVATE_HTTP_BODY" },
    })]);
    write(root, ".agentic.local.json", '{"baseUrl":"PRIVATE_ENDPOINT","apiKey":"PRIVATE_KEY"}');
    write(root, `pipeline/06_recheck/output/sample/${ASSESSMENT}/findings/F-1/r0001/evidence/check.json`, "PRIVATE_EVIDENCE_BODY");
    const html = generateDashboard(root);
    assert.ok(!/PRIVATE_(?:SUMMARY|PARAMETER|ERROR|LIMIT|HTTP_BODY|ENDPOINT|KEY|EVIDENCE_BODY)/.test(html));
    const event = loadObservations(root, []).events[0];
    assert.ok(!Object.hasOwn(event, "summary"));
    assert.ok(!Object.hasOwn(event, "parameters"));
  });
});

// Skipped for the same reason as the reference-map test above.
test("does not join a finding to another assessment's artifact or an unbound session", { skip: "stale: reference-map UI was replaced by task diagrams" }, () => {
  withFixture((root) => {
    completeFixture(root);
    sessionFixture(root, [
      eventFixture({ evidence: [{ reference: `pipeline/06_recheck/output/sample/${"d".repeat(32)}/findings/F-1/r0001/evidence/test.json` }] }),
      eventFixture({ assessment: undefined, evidence: [{ reference: `pipeline/06_recheck/output/sample/${ASSESSMENT}/findings/F-1/r0001/evidence/test.json` }] }),
    ]);
    const html = generateDashboard(root);
    assert.ok(!html.includes("Recorded events linked to this finding:"));
    expectContains(html, "No run-bound evidence/test events are linked to this finding.");
    expectContains(html, "Assessment: not bound");
  });
});

test("excludes malformed, mixed-identity and unsafe reference events with diagnostics", () => {
  withFixture((root) => {
    completeFixture(root);
    sessionFixture(root, [
      eventFixture({ run_id: "d".repeat(32) }),
      eventFixture({ evidence: [{ reference: "../outside" }] }),
      eventFixture({ evidence: [{ reference: "https://example.invalid" }] }),
      eventFixture({ evidence: [{ reference: "local-id", bytes: -1 }] }),
      eventFixture({ owner_approval: { status: "approved" } }),
      eventFixture(),
    ]);
    const diagnostics = [];
    const data = loadObservations(root, diagnostics);
    assert.equal(data.events.length, 1);
    assert.equal(diagnostics.length, 5);
    write(root, `ops/runs/${SESSION}/events.jsonl`, JSON.stringify(eventFixture()) + "\n" + '{"partial":');
    const partialWarnings = [];
    assert.equal(loadObservations(root, partialWarnings).events.length, 1);
    assert.equal(partialWarnings.length, 1);
    assert.ok(partialWarnings[0].includes("line 2"));
  });
});

test("rejects oversized metadata, mismatched contexts and symbolic-link logs", () => {
  withFixture((root) => {
    completeFixture(root);
    sessionFixture(root, [], { run_id: "f".repeat(32) });
    const warnings = [];
    assert.equal(loadObservations(root, warnings).sessions.length, 0);
    assert.equal(warnings.length, 1);
    sessionFixture(root);
    write(root, `ops/runs/${SESSION}/events.jsonl`, "x".repeat(1024 * 1024 + 1));
    const sizeWarnings = [];
    assert.equal(loadObservations(root, sizeWarnings).events.length, 0);
    assert.equal(sizeWarnings.length, 1);
    if (process.platform !== "win32") {
      const path = join(root, "ops", "runs", SESSION, "events.jsonl");
      rmSync(path);
      write(root, "elsewhere.jsonl", JSON.stringify(eventFixture()));
      symlinkSync(join(root, "elsewhere.jsonl"), path);
      const linkWarnings = [];
      assert.equal(loadObservations(root, linkWarnings).events.length, 0);
      assert.equal(linkWarnings.length, 1);
    }
  });
});
