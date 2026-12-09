
  // Per-task layered diagram, the data: one box per layer item, filled ONLY from what the task already
  // recorded (stage_events, graph, report_sha). A box without a record is an ERROR "missing record: <what>"; nothing is invented.
  const trkMsgs = (data, kind) => (data.stage_events || []).filter((e) => e.kind === kind).map((e) => e.message);
  const trkJson = (text) => { try { return JSON.parse(text); } catch (error) { return {}; } };
  const trkRank = { confirmed: 3, provisional: 2, undetermined: 1 };
  const trkName = { zap: "ZAP", nmap: "nmap" };

  function trkReads(data) {
    const line = /consulted: (.*)\.$/.exec(trkMsgs(data, "layer_reads")[0] || "");
    return line ? line[1].split("; ").map((s) => s.split(" ")) : [];
  }

  function trkApprovals(data) {
    return [...trkMsgs(data, "approval_preapproved"), ...trkMsgs(data, "approval_granted")].map((m) => {
      const id = /pre-approval '([^']+)'/.exec(m), who = /(?:from|name) '([^']*)'/.exec(m);
      return { tool: m.split(" ")[0], id: id ? id[1] : "asked, then granted", mode: (/Scan mode: ([\w-]+)/.exec(m) || [])[1],
        who: /DEV auto|standing accept/i.test(m) ? "DEV auto" : who ? "owner: " + who[1] : "owner" };
    });
  }

  function trkVerdicts(graph) {
    const best = new Map(), tries = { confirmed: 0, provisional: 0, undetermined: 0 };
    for (const n of graph.filter((g) => g.kind === "fact" && /^Garage/.test(g.label))) {
      const subject = n.label.split(" for ")[1] || n.label;
      const v = /confirmed/.test(n.label) ? "confirmed" : /provisional/.test(n.label) ? "provisional" : "undetermined";
      tries[v]++;
      if (!best.has(subject) || trkRank[v] > trkRank[best.get(subject)]) best.set(subject, v);
    }
    const count = (v) => [...best.values()].filter((x) => x === v).length;
    return { confirmed: count("confirmed"), provisional: count("provisional"), undetermined: count("undetermined"), total: best.size, tries };
  }

  const trkWrap = (t, n, k) => { const r = Array.from({ length: k }, (_, i) => t.slice(i * n, (i + 1) * n)).filter(Boolean); if (t.length > n * k) r[k - 1] = r[k - 1].slice(0, n - 1) + "\u2026"; return r; };
  const trkWhy = (data, tool) => { const w = trkMsgs(data, "agent_why").map(trkJson).filter((e) => e.tool === tool).pop(); return w ? w.why : "not stated"; };

  // PROVE, one box per hypothesis from the 'hypothesis' record: claim, refutation result, verdict; severity apart.
  function trkHypos(data) {
    const best = new Map();
    for (const h of trkMsgs(data, "hypothesis").map(trkJson)) { const k = h.subject + "|" + h.claim, v = h.status || "undetermined"; if (!best.has(k) || trkRank[v] >= trkRank[best.get(k).status || "undetermined"]) best.set(k, h); }
    return [...best.values()].map((h) => {
      const d = h.detail || "", m = /^survived:(\d+\/\d+)/.exec(d), ref = m ? "survived " + m[1] : d ? d.replace(/^refutation_void:?/, "void: ") : "not recorded";
      return { title: clip(h.subject, 24), has: true, at: 1, bold: false, ev: [...trkWrap("Hypothesis: " + (h.claim || "not recorded"), 30, 2), "Refutation attempts:", ref, "Verdict: " + (h.status || "not recorded"), ...(h.origin ? ["agent-found", ...trkWrap("based on: " + (h.based_on || "not stated"), 30, 2)] : []), clip("CVSS " + (h.cvss_scored ? h.cvss_scored.score + " " + h.cvss_scored.rating : "not scored") + " / " + (h.severity || "-"), 30)] };
    });
  }

  // FIX priority, same rules as tools/risk_priority.py (no CVE in the record: KEV/EPSS n/a); from the recorded cvss + class.
  const trkEffort = (cls) => /missing-|header|version-disclosure|banner|cookie/.test(cls) ? "low" : "medium";
  function trkFix(data) {
    const done = trkMsgs(data, "hypothesis").map(trkJson).filter((h) => h.status === "confirmed"), seen = new Set();
    const rows = done.filter((h) => !seen.has(h.subject + h.claim) && seen.add(h.subject + h.claim)).map((h) => {
      const c = h.cvss_scored, e = trkEffort(String(h.subject || "").toLowerCase()), p = !c || c.score < 4 ? "P4" : c.score < 7 ? "P3" : "P2";
      return "Priority " + p + " \u00b7 not in KEV \u00b7 EPSS n/a (no CVE) \u00b7 " + (c ? "CVSS " + c.score + " " + c.rating : "CVSS n/a") + " \u00b7 " + (e === "low" ? "low effort -> quick win" : "medium effort");
    });
    const r = data.remediation, fix = r && r.pr_url ? ["PR #" + r.pr_number + " (" + r.pr_url + ")", "retest: " + (r.retest || "not run")] : [];
    return rows.length ? [...rows[0].split(" \u00b7 "), ...(rows.length > 1 ? ["+" + (rows.length - 1) + " more"] : []), ...fix] : ["nothing confirmed"];
  }

  function trkBoxes(data, ended) {
    const g = data.graph, apps = trkApprovals(data), reads = trkReads(data), v = trkVerdicts(g), sha = data.report_sha;
    const tele = trkMsgs(data, "telemetry").map(trkJson), consumed = trkMsgs(data, "approval_consumed").length;
    const scan = (key) => g.find((n) => n.kind === "intent" && n.label === "scan " + key);
    const modeOf = (key) => (apps.find((a) => a.tool === "scan_" + key && a.mode) || {}).mode || "baseline";
    const box = (title, ev, has, at, bold) => ({ title, ev, has, at, bold });
    const gone = (what) => ["missing record:", ...trkWrap(what, 28, 2)];
    const files = (test, miss) => { const f = reads.filter((r) => test.test(r[0])); return f.length ? f.map((r) => box(clip(r[0], 24), ["door: " + r[1]], true, -1)) : [box(miss, gone("layer read of " + miss), false, -1)]; };
    const runs = trkMsgs(data, "toolrun").map(trkJson), gates = runs.filter((r) => r.gate);
    const tool = (key) => { const s = scan(key), r = runs.filter((x) => (x.tool || "").startsWith(key === "zap" ? "zap" : "nmap")).pop(), ok = !!r && r.exit !== null && r.exit !== undefined;
      if (!s) return box(trkName[key] + " container", ["not run"], true, 0);
      return box(trkName[key] + " container", ok ? ["exit " + r.exit + ", " + Math.round(r.seconds) + " s", r.timed_out ? "timed out" : "ran: " + s.state] : gone("container exit and duration of " + trkName[key]), ok, 0); };
    const gateBox = box("Rust toolbox gate", gates.length ? [gates[0].gate.verdict + " \u00b7 " + gates[0].gate.mode, "binary " + gates[0].gate.binary, "sha " + gates[0].gate.sha, ...gates.map((r) => r.tool + ": " + ({ allow: "allowed", deny: "denied" }[r.gate.verdict] || r.gate.verdict))].slice(0, 6) : gone("Rust gate decision"), gates.length > 0, 0);
    const chose = (key) => scan(key) && box("Agent chose " + trkName[key], [modeOf(key) + (/active/.test(modeOf(key)) && !/passive/.test(modeOf(key)) ? " (active)" : " (passive)"), ...trkWrap("based on: " + trkWhy(data, "scan_" + key), 30, 2)], true, 0, true);
    const sig = tele.reduce((n, t) => n + ((t.counts || {}).signals || 0), 0);
    const hasVerify = g.some((n) => n.kind === "intent" && /^verify/.test(n.label)) || v.total > 0;
    const current = ended ? 3 : hasVerify ? 1 : 0, disclosure = trkMsgs(data, "disclosure")[0];
    const lanes = [
      { name: "People & screens", edge: "", boxes: [box("Launch screen", [disclosure ? clip(disclosure.replace(/^Disclosure accepted by /, "disclosure: "), 28) : "missing record: disclosure"], !!disclosure, -1), box("Owner / DEV auto", [apps.length ? apps[0].who : "missing record: approval"], apps.length > 0, -1)] },
      { name: "Identity", edge: "harness injected", boxes: [...files(/MANIFESTO/, "identity/MANIFESTO.md"), ...(reads.some((r) => /AGENTS/.test(r[0])) ? files(/AGENTS/) : [box("identity/AGENTS.md", gone("layer read of AGENTS.md"), false, -1)])] },
      { name: "Workflow", edge: "stage contract", boxes: files(/CONTEXT/, "pipeline stage CONTEXT.md") },
      { name: "Knowledge", edge: "notes read", boxes: files(/^knowledge/, "knowledge files") },
      { name: "Agent runtime", edge: "agent decides", boxes: [...["zap", "nmap"].map(chose).filter(Boolean), box("Kernel", [data.task.planner ? "planner: " + data.task.planner : "missing record: planner"], !!data.task.planner, 0)] },
      { name: "Capabilities", edge: "tool call", boxes: [gateBox, box("Python toolbox gate", consumed > 0 ? ["approvals used: " + consumed] : gone("approval consumed"), consumed > 0, 0), tool("zap"), tool("nmap"), box("Signals", tele.length ? ["candidates: " + sig] : gone("telemetry counts"), tele.length > 0, 0)] },
      { name: "Governance", edge: "approve, verify", boxes: [...apps.slice(0, 3).map((a) => box("Approval " + clip(a.tool.replace(/_/g, " "), 14), [clip(a.id, 28), a.who], true, 0)), box("Garage 2.0", v.total ? ["Findings: " + [v.confirmed + " confirmed", v.provisional + " provisional", v.undetermined + " undetermined"].filter((t) => !t.startsWith("0 ")).join(" \u00b7 "), "Attempts: " + (v.tries.confirmed + v.tries.provisional + v.tries.undetermined), "(" + ["confirmed", "provisional", "undetermined"].filter((k) => v.tries[k]).map((k) => v.tries[k] + " " + k).join(", ") + ")"] : gone("Garage verdict"), v.total > 0, 1)] },
      ...Array.from({ length: Math.ceil(trkHypos(data).length / 5) }, (_, i) => ({ name: "PROVE: hypotheses " + (i * 5 + 1) + "-" + Math.min(i * 5 + 5, trkHypos(data).length), edge: "refute, then verdict", boxes: trkHypos(data).slice(i * 5, i * 5 + 5) })),
      { name: "Operations", edge: "report", boxes: [box("Telemetry", tele.length ? tele.map((t) => t.tool + ": " + Object.entries(t.counts || {}).map(([k, n]) => k + " " + n).join(" ")).slice(0, 2) : gone("telemetry"), tele.length > 0, 2), box("Report hash", [sha ? "sha256 " + sha.slice(0, 12) : "missing record: report hash"], !!sha, 2), box("FIX", trkFix(data), !!sha, 2)] },
    ];
    for (const lane of lanes) for (const b of lane.boxes) b.state = b.has ? "done" : ended ? "error" : b.at === current ? "current" : "waiting";
    return { lanes, stage: current, band: ["FIND", "PROVE", "FIX"].map((name, i) => ({ name, state: i < current ? "done" : i === current ? "current" : "waiting" })) };
  }
