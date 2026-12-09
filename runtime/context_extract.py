"""High-value lines from an app's context bundle, each tagged with its source file and section. Pure text in, text out."""

import re

CELL = re.compile(r"\s*\|\s*")
BOLD_OR_TICK = re.compile(r"[*`]")


def section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return match.group(1) if match else ""


def rows(block):
    for line in block.splitlines():
        if line.startswith("|") and not re.match(r"\|[-| ]+\|?$", line):
            yield [BOLD_OR_TICK.sub("", c) for c in CELL.split(line.strip().strip("|"))]


def runtimes(text):
    out = [f"{r[1]} {r[2]} v{r[3].split(' (')[0]} {r[5].split(':')[0]}" for r in rows(section(text, "Do the runtimes")) if len(r) >= 6 and r[1] != "Product"]
    return "[CONTEXT.md §runtime support] " + "; ".join(dict.fromkeys(out)) if out else ""


def internet(text):
    out = [f"{r[1]} {r[2]} ({r[3].split(' (')[0].rsplit('/', 1)[-1]})" for r in rows(section(text, "What the internet reaches")) if len(r) >= 4 and r[2].isdigit()]
    return "[CONTEXT.md §internet-reachable, unauthenticated GET status] " + "; ".join(dict.fromkeys(out)) if out else ""


def code_paths(text):
    paths = [l.split("\t")[0] for l in text.splitlines() if l.startswith("/") and "\t" in l]
    return "[probes/code-paths.tsv] paths the code registers: " + " ".join(paths) if paths else ""


def packages(text):
    out, ids = [], {}
    for r in rows(text):
        if len(r) >= 8 and r[7].startswith("CVE-"):
            out.append(f"{r[2]} {r[3]}")
            ids.setdefault(f"{r[2]} {r[3]}", []).append(r[7])
    return "[deps/vulnerabilities.md] " + "; ".join(f"{k} {','.join(ids[k][:2])}" for k in ids) if out else ""


def threat(text, limit=260):
    out = []
    for name in ("Purpose", "Users", "Trust boundaries"):
        body = " ".join(l for l in section(text, name).splitlines() if not l.startswith("|")).split()
        body = " ".join(body)
        if body:
            out.append(f"§{name}: {body[:limit]}")
    return "[threat-model.md] " + " ".join(out) if out else ""
