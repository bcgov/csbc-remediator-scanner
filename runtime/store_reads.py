"""Read-only views of a task: its graph, events and evidence."""

import hashlib

from . import app_knowledge
from .contracts import LIMITS, RuntimeFault, decode_json, identifier


class ReadsMixin:
    def graph(self, task_id):
        with self.lock:
            task = self._task(task_id)
            nodes = []
            for row in self.db.execute("SELECT * FROM nodes WHERE task_id=? ORDER BY rowid", (task_id,)):
                node = dict(row)
                node.pop("claim")
                node["payload"] = decode_json(node["payload"])
                nodes.append(node)
            return {
                "assets": {
                    "nodes": [dict(row) for row in self.db.execute(
                        "SELECT * FROM assets WHERE app IN (?,?) ORDER BY kind,id", (task["app"], app_knowledge.of(task["app"])))],
                    "edges": [dict(row) for row in self.db.execute(
                        "SELECT * FROM asset_edges WHERE app IN (?,?)", (task["app"], app_knowledge.of(task["app"])))],
                },
                "exploration": {
                    "nodes": nodes,
                    "edges": [dict(row) for row in self.db.execute(
                        "SELECT * FROM edges WHERE task_id=?", (task_id,))],
                },
                "anchors": [dict(row) for row in self.db.execute(
                    "SELECT task_id,node_id,asset_id FROM anchors WHERE task_id=?", (task_id,))],
                "coverage": self._coverage(task_id, task["app"]),
                "limits": list(LIMITS),
            }

    def events(self, task_id):
        with self.lock:
            self._task(task_id)
            return [dict(row) for row in self.db.execute(
                "SELECT * FROM events WHERE task_id=? ORDER BY sequence LIMIT 200", (task_id,))]

    def evidence(self, task_id, evidence_id):
        identifier(evidence_id)
        with self.lock:
            self._task(task_id)
            row = self.db.execute("SELECT * FROM evidence WHERE task_id=? AND id=?",
                                  (task_id, evidence_id)).fetchone()
            if row is None:
                raise RuntimeFault("Evidence was not found for this task.", "not_found")
            entry = dict(row)
            body = entry.pop("body")
            if hashlib.sha256(body.encode()).hexdigest() != entry["sha256"]:
                raise RuntimeFault("Stored evidence digest does not match.", "evidence_mismatch")
            entry["body"] = decode_json(body)
            return entry
