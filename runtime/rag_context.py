"""Offline RAG citations (WSTG/ASVS/Cheat Sheet/CWE) for the planner prompt; every failure is text, never raised."""

import re

from tools import rag_query

CWE_ID = re.compile(r"CWE-[0-9]{1,5}")
MAX_CITATIONS = 3
SOURCES = ("wstg", "ASVS", "CheatSheetSeries")
BUDGET = 700


def citations(*texts):
    """(prompt text, layer_reads message) for the CWE ids / finding titles in `texts`; ("", "") when nothing matches."""
    try:
        query = " ".join(sorted(set(CWE_ID.findall(" ".join(texts))))) or " ".join(texts)[:200]
        found, seen = [], set()
        for source in SOURCES + (None,):
            for hit in rag_query.query(query, 1, source, width=160):
                if hit["path"] not in seen and len(found) < MAX_CITATIONS:
                    seen.add(hit["path"])
                    found.append(f"[{hit['source']} {hit['version']}] {hit['heading']}: {hit['text']}")
        if not found:
            return "", ""
        return ("Reference citations (local RAG): " + " | ".join(found))[:BUDGET], f"RAG knowledge read: {len(found)} citations for '{query[:60]}'"
    except Exception as error:
        return "", f"RAG lookup failed ({type(error).__name__})"
