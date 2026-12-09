  // Scan coverage in plain words: parts in scope for this scan vs parts known for the app overall.
  function coverageParts(coverage) {
    const scope = coverage.in_scope || 0, done = coverage.in_scope_covered || 0;
    const parts = [element("span", "This scan checked " + done + " of " + scope + " parts in scope", "note"),
      element("small", coverage.total + " parts known for this app in total", "note")];
    const missed = coverage.assets.filter((a) => a.in_scope && a.status !== "covered");
    if (missed.length) {
      const list = element("details", undefined, "note");
      list.append(element("summary", "Not checked in this scan (" + missed.length + ")", "note"));
      missed.forEach((a) => list.append(element("div", a.label + " \u00b7 " + a.kind, "note")));
      parts.push(list);
    }
    return parts;
  }

  // Approval notes as a small table (same look as the Run history table); a missing field says so.
  function approvalTable(notes) {
    const wrap = element("div", undefined, "table-wrap");
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", "Approvals for this task");
    const table = document.createElement("table");
    const head = table.createTHead().insertRow();
    for (const name of ["Tool", "Approved by", "Mode"]) head.append(element("th", name));
    const body = table.createTBody();
    for (const note of notes) {
      const who = /(?:from|name|by|operator-entered name) '([^']*)'/.exec(note);
      const mode = /Scan mode: ([\w-]+)/.exec(note);
      const row = body.insertRow();
      row.append(element("td", note.split(" ")[0] || "not recorded"),
        element("td", /DEV auto|standing accept/i.test(note) ? "DEV auto" : who ? who[1] : "not recorded"),
        element("td", mode ? mode[1] : "not recorded"));
    }
    wrap.style.marginBottom = "1rem";
    wrap.append(table);
    return wrap;
  }
