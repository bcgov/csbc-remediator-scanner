// Overview intro card: what the app does. Static text, shown with or without a token, placed right under the section heading.
(() => {
  "use strict";
  const host = document.getElementById("overview");
  if (!host || host.querySelector("[data-overview-intro]")) return;
  const make = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const card = make("article", undefined, "card");
  card.setAttribute("data-overview-intro", "1");
  const title = make("div", undefined, "card-title");
  title.append(make("h3", "What CSBC Remediator Scanner does"));
  const body = make("p", "An agentic app for security remediation. An AI agent assesses approved, running applications, proves each finding before any fix, and guides the remediation. Human-in-the-loop gates approve the scope, review the change and merge it. Still a prototype.");
  const items = [
    ["FIND", "M12 5a7 7 0 1 0 0 14a7 7 0 0 0 0-14zM12 2v4M12 18v4M2 12h4M18 12h4", "Map the attack surface and triage by severity."],
    ["PROVE", "M5 13l4 4L19 7", "Test each hypothesis. No proof, no patch."],
    ["FIX", "M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z", "Patch, recheck with the same test, report."],
  ];
  const SVG = "http://www.w3.org/2000/svg";
  const glyphIcon = (d) => {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "18");
    svg.setAttribute("height", "18");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "#fff");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", d);
    svg.append(path);
    return svg;
  };
  const list = make("ul");
  list.style.cssText = "list-style:none;padding:0;margin:.75rem 0 0;display:grid;gap:.6rem";
  for (const [label, glyph, text] of items) {
    const row = make("li");
    row.style.cssText = "display:flex;align-items:center;gap:.6rem";
    const icon = make("span");
    icon.append(glyphIcon(glyph));
    icon.setAttribute("aria-hidden", "true");
    icon.style.cssText = "background:var(--gold);color:#fff;font-weight:700;width:1.9rem;height:1.9rem;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;flex:none";
    const name = make("strong", label);
    name.style.color = "var(--gold)";
    row.append(icon, name, document.createTextNode(" \u2014 " + text));
    list.append(row);
  }
  card.style.borderTop = "3px solid var(--gold)";
  card.style.marginBottom = "1rem";
  card.append(title, body, list);
  const heading = host.querySelector(".section-heading");
  if (heading) heading.after(card); else host.prepend(card);
})();
