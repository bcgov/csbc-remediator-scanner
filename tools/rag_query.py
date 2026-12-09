#!/usr/bin/env python3
"""Query the local RAG DB: rag_query.py [-k N] [--source S] terms... -> top-k chunks (offline)."""
import argparse
import re
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "ops" / "knowledge-corpus" / "rag.sqlite"


def query(text, k=3, source=None, db_path=DB, width=300):
    terms = re.findall(r"[A-Za-z0-9]+", text)  # split slugs: FTS5 reads "a-b-c" as one phrase
    if not terms or not Path(db_path).exists():
        return []
    match = " OR ".join('"%s"' % t for t in terms)
    sql = "SELECT source, version, license, path, heading, text FROM chunks WHERE chunks MATCH ?"
    args = [match]
    if source:
        sql += " AND source = ?"
        args.append(source)
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        found = db.execute(sql + " ORDER BY bm25(chunks, 0, 0, 0, 0, 5, 1) LIMIT ?", args + [k]).fetchall()
    finally:
        db.close()
    keys = ("source", "version", "license", "path", "heading", "text")
    return [dict(zip(keys, r), text=r[5][:width]) for r in found]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("terms", nargs="+")
    p.add_argument("-k", type=int, default=3)
    p.add_argument("--source")
    a = p.parse_args()
    for r in query(" ".join(a.terms), a.k, a.source):
        print(f"[{r['source']} {r['version']}] {r['heading']} ({r['path']})\n  {r['text']!r}")


if __name__ == "__main__":
    main()
