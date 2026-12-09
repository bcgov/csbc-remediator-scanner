#!/usr/bin/env python3
"""Check relative links in tracked Markdown files. Exit 1 when any target is missing.

Use --refs to also list backticked repo paths (e.g. `tools/engine.py`) that do not exist.
"""
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
REF = re.compile(r"`((?:[\w.-]+/)+[\w.-]+\.(?:md|py|mjs|js|json|sh|rs|toml|yml|yaml|html|css|ts|tsx|svg|txt))`")
FENCE = re.compile(r"^\s*```")


def tracked_markdown():
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / p for p in out.stdout.splitlines()
            if (ROOT / p).exists() and not p.startswith("test/run-report/")]  # expected-output fixtures


def main():
    refs = "--refs" in sys.argv
    bad = 0
    for md in tracked_markdown():
        in_fence = False
        for no, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            if FENCE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for m in LINK.finditer(line):
                target = m.group(1)
                if re.match(r"^(https?:|mailto:|#|tel:)", target):
                    continue
                path = unquote(target.split("#", 1)[0])
                if not path:
                    continue
                base = ROOT if path.startswith("/") else md.parent
                if not (base / path.lstrip("/")).exists():
                    print(f"{md.relative_to(ROOT)}:{no}: broken link -> {target}")
                    bad += 1
            if refs:
                for m in REF.finditer(line):
                    p = m.group(1)
                    if "*" in p or "<" in p:
                        continue
                    if not (ROOT / p).exists() and not (md.parent / p).exists():
                        print(f"{md.relative_to(ROOT)}:{no}: missing path ref -> {p}")
                        bad += 1
    print("clean" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
