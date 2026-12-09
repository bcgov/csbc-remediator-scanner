"""Validation and digests of a capability result."""

from . import app_knowledge
from .contracts import COVERAGE_LIMIT, RuntimeFault, decode_json, encode_json
from .store_constants import (
    VERDICTS,
    WRITEBACK_ALLOWED,
    WRITEBACK_MAX_BYTES,
    WRITEBACK_REQUIRED,
    WRITEBACK_SUMMARY_MAX,
)


class ResultChecksMixin:
    @staticmethod
    def _checked_result(result):
        """Refuse a malformed write-back result with a RuntimeFault, never a KeyError. Returns the encoded body."""
        refused = RuntimeFault("Write-back result does not match the registered capability.")
        if not isinstance(result, dict) or not WRITEBACK_REQUIRED <= set(result) <= WRITEBACK_ALLOWED:
            raise refused
        summary = result["summary"]
        if (not isinstance(summary, str) or not 1 <= len(summary) <= WRITEBACK_SUMMARY_MAX
                or result["verdict"] not in VERDICTS):
            raise refused
        if not isinstance(result["assets"], list) or any(
                not isinstance(asset, dict) or not set(asset) <= {"key", "kind", "label"}
                or any(not isinstance(value, str) for value in asset.values())
                for asset in result["assets"]):
            raise refused
        # Every other field is a flat scalar, so nesting depth never reaches the encoder.
        if any(not isinstance(value, (str, int, float, bool, type(None)))
               for name, value in result.items() if name != "assets"):
            raise refused
        try:
            body = encode_json(result)
        except (TypeError, ValueError, RecursionError) as error:
            raise refused from error
        if len(body.encode()) > WRITEBACK_MAX_BYTES:
            raise RuntimeFault("Write-back result exceeds its size limit.")
        return body

    def _coverage(self, task_id, app):
        """Anchor-based ledger: completed intents of this task anchored to each app asset."""
        rows = []
        scoped = {row[0] for row in self.db.execute(
            "SELECT DISTINCT asset_id FROM anchors WHERE task_id=?", (task_id,))}  # scope = anchored by this task
        for asset in self.db.execute(
                "SELECT id,asset_key,kind,label FROM assets WHERE app IN (?,?)", (app, app_knowledge.of(app))).fetchall():
            count = self.db.execute(
                "SELECT COUNT(DISTINCT n.id) FROM anchors k JOIN nodes n "
                "ON n.task_id=k.task_id AND n.id=k.node_id "
                "WHERE k.task_id=? AND k.asset_id=? AND n.kind='intent' AND n.state='completed'",
                (task_id, asset["id"])).fetchone()[0]
            rows.append({"asset_id": asset["id"], "key": asset["asset_key"], "kind": asset["kind"],
                         "label": asset["label"], "intents": count,
                         "status": "covered" if count else "uncovered",
                         "in_scope": asset["id"] in scoped})
        rows.sort(key=lambda row: (row["status"] == "covered", not row["in_scope"], row["kind"], row["asset_id"]))
        covered = sum(row["status"] == "covered" for row in rows)
        scope = [row for row in rows if row["in_scope"]]
        return {"in_scope": len(scope), "in_scope_covered": sum(r["status"] == "covered" for r in scope),
                "total": len(rows), "covered": covered, "uncovered": len(rows) - covered,
                "truncated": len(rows) > COVERAGE_LIMIT, "assets": rows[:COVERAGE_LIMIT]}

    def _digest(self, task_id, app):
        """Deterministic round summary from measured write-back. No model prose is used."""
        round_number = self._task(task_id)["used_rounds"]
        for row in self.db.execute("SELECT payload FROM nodes WHERE task_id=? AND kind='digest'",
                                   (task_id,)):
            if decode_json(row[0]).get("round") == round_number:
                return None

        def count(kind):
            return self.db.execute("SELECT COUNT(*) FROM nodes WHERE task_id=? AND kind=?",
                                   (task_id, kind)).fetchone()[0]

        coverage = self._coverage(task_id, app)
        summary = {"round": round_number, "intents": count("intent"), "facts": count("fact"),
                   "findings": count("finding"), "covered_assets": coverage["in_scope_covered"],
                   "total_assets": coverage["in_scope"], "known_assets": coverage["total"], "synthetic": True}
        digest_id = self._node(
            task_id, "digest",
            f"Round {round_number}: {summary['intents']} intents, {summary['facts']} facts, "
            f"{summary['findings']} findings. This scan checked {summary['covered_assets']} of "
            f"{summary['total_assets']} parts in scope; {summary['known_assets']} parts known for this app in total.", "recorded", payload=summary)
        for row in self.db.execute("SELECT id FROM nodes WHERE task_id=? AND kind='fact' ORDER BY rowid",
                                   (task_id,)).fetchall():
            self._edge(task_id, digest_id, row[0], "derived_from")
        return digest_id
