#!/usr/bin/env python3
"""Build ops/knowledge-corpus/rag.sqlite (FTS5/BM25 over corpus chunks). Idempotent, offline."""
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "ops" / "knowledge-corpus"
DB = CORPUS / "rag.sqlite"
MAX = 1500
HEAD = re.compile(r"^#{1,6}\s+(.*)")


def split(text, limit=MAX):
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        cut = cut if cut > limit // 2 else limit
        yield text[:cut].strip()
        text = text[cut:]
    if text.strip():
        yield text.strip()


def md_chunks(path):
    heading, buf = path.stem, []
    for line in path.read_text(errors="ignore").splitlines():
        m = HEAD.match(line)
        if m:
            yield from ((heading, c) for c in split("\n".join(buf)))
            heading, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    yield from ((heading, c) for c in split("\n".join(buf)))


def xml_chunks(path, tag, prefix):
    for _, el in ET.iterparse(path):
        if el.tag.split("}")[-1] == tag and el.get("ID"):
            desc = " ".join(" ".join(e.itertext()).strip() for e in el if e.tag.split("}")[-1] == "Description")
            heading = f"{prefix}-{el.get('ID')} {el.get('Name', '')}"
            yield from ((heading, c) for c in split(f"{heading}. {desc}"))
            el.clear()


def rows(src):
    base = ROOT / src["path"]
    meta = (src["source"], src["version"], src["license"])
    if src["source"] in ("CWE", "CAPEC"):
        tag, prefix = ("Weakness", "CWE") if src["source"] == "CWE" else ("Attack_Pattern", "CAPEC")
        for f in base.glob("*.xml"):
            for h, t in xml_chunks(f, tag, prefix):
                yield (*meta, str(f.relative_to(ROOT)), h, t)
    else:
        for f in sorted(base.rglob("*.md")):
            for h, t in md_chunks(f):
                yield (*meta, str(f.relative_to(ROOT)), h, t)


def main():
    sources = json.loads((ROOT / "knowledge" / "corpus" / "sources.json").read_text())
    tmp = DB.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.execute("CREATE VIRTUAL TABLE chunks USING fts5(source UNINDEXED, version UNINDEXED, license UNINDEXED, path UNINDEXED, heading, text, tokenize='porter unicode61')")
    for src in sources:
        db.executemany("INSERT INTO chunks(source,version,license,path,heading,text) VALUES (?,?,?,?,?,?)", rows(src))
    db.commit()
    n = db.execute("SELECT count(*) FROM chunks").fetchone()[0]
    db.close()
    tmp.replace(DB)
    print(f"{DB.relative_to(ROOT)}: {n} chunks")


if __name__ == "__main__":
    sys.exit(main())
