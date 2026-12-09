"""Writing a measured capability result back into the graph."""

import hashlib

from . import capabilities, fixtures, hypothesis_event
from .contracts import LEASE_SECONDS, RuntimeFault, decode_json, deadline_passed
from .store_constants import EXPECTED_PHASE, FIXTURE_TOOLS, VERIFY_VERDICTS, new_id


class WritebackMixin:
    def _verification_verdict(self, task_id):
        """Latest verdict per hypothesis (recipe_ref + vulnclass). A confirmed hypothesis is the task's headline verdict (a real finding exists; per-hypothesis detail stays in the report); otherwise the shared verdict only when all agree."""
        latest = {}
        for intent_id, raw in self.db.execute(
                "SELECT e.intent_id,e.body FROM evidence e JOIN nodes n ON n.id=e.intent_id "
                "WHERE e.task_id=? AND n.tool=? ORDER BY e.rowid", (task_id, capabilities.VERIFY_TOOL)):
            body = decode_json(raw)
            try:
                inner = decode_json(body["evidence"])
                ref = (inner["garage"].get("recipe_ref"), inner["tags"].get("vulnclass"))
                verdict = body["verdict"] if body["verdict"] in VERIFY_VERDICTS else "undetermined"
            except (RuntimeFault, KeyError, TypeError, AttributeError):
                ref, verdict = None, "undetermined"
            latest[ref if ref and all(isinstance(p, str) and p for p in ref) else intent_id] = verdict
        verdicts = set(latest.values())
        return "confirmed" if "confirmed" in verdicts else (next(iter(verdicts)) if len(verdicts) == 1 else "undetermined")

    def writeback(self, task_id, intent_id, claim, result):
        with self.transaction():
            task = self._task(task_id)
            if task["status"] not in ("running", "pausing"):
                raise RuntimeFault("Write-back is refused: the task is not running.")
            now = self.clock()
            if deadline_passed(task, now):
                raise RuntimeFault("Write-back is refused: the wall-clock budget expired.",
                                   code="budget_exhausted")
            row = self.db.execute(
                "SELECT state,claim,tool,last_heartbeat_at FROM nodes WHERE id=? AND task_id=?",
                (intent_id, task_id)).fetchone()
            if row is None or row["state"] != "claimed" or row["claim"] != claim:
                raise RuntimeFault("Write-back requires the current task's claim token.")
            if row["last_heartbeat_at"] is None or now - row["last_heartbeat_at"] > LEASE_SECONDS:
                raise RuntimeFault("Write-back is refused: the worker lease expired.")
            body = self._checked_result(result)  # shape, size and vocabulary, before anything is inserted
            keys = capabilities.get(row["tool"]).asset_keys(task)
            if (not isinstance(result, dict) or result.get("phase") != EXPECTED_PHASE[row["tool"]]
                    or not isinstance(result.get("assets"), list)
                    or not all(isinstance(a, dict) and isinstance(a.get("key"), str)
                               and isinstance(a.get("kind"), str) and isinstance(a.get("label"), str)
                               for a in result["assets"])
                    or len(result["assets"]) != len(keys)
                    or {a["key"] for a in result["assets"]} != set(keys)):
                raise RuntimeFault("Write-back result does not match the registered capability.")
            # A fixture's asset kind and label always come from the static fixtures registry, never
            # from the write-back payload itself, even if a payload claims otherwise. A scan tool has
            # no such static registry (its assets are not the same three every time), so its kind and
            # label come from its own, already-validated, result.
            fixture_registry = {asset["key"]: asset for asset in fixtures.ASSETS}
            evidence_id = new_id()
            digest = hashlib.sha256(body.encode()).hexdigest()
            self.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?)",
                            (evidence_id, task_id, intent_id, digest, len(body.encode()), body))
            assets, app = {}, task["app"]
            for asset in result["assets"]:
                asset_id = self._asset_id(app, asset["key"])
                assets[asset["key"]] = asset_id
                if row["tool"] in FIXTURE_TOOLS:
                    kind, label = fixture_registry[asset["key"]]["kind"], fixture_registry[asset["key"]]["label"]
                else:
                    kind, label = asset["kind"], asset["label"]
                self.db.execute(
                    "INSERT OR IGNORE INTO assets(id,app,asset_key,kind,label) VALUES(?,?,?,?,?)",
                    (asset_id, app, asset["key"], kind, label))
            if row["tool"] in FIXTURE_TOOLS:
                for source, target in (("app", "service"), ("service", "endpoint")):
                    self.db.execute("INSERT OR IGNORE INTO asset_edges VALUES(?,?,?,'contains')",
                                    (app, assets[source], assets[target]))
            payload = {key: value for key, value in result.items() if key != "assets"}
            payload.update(evidence_id=evidence_id, sha256=digest)
            fact_id = self._node(task_id, "fact", result["summary"], "observed", payload=payload)
            self._edge(task_id, intent_id, fact_id, "yields")
            anchored = [intent_id, fact_id, self._goal(task_id)]
            if result["verdict"] == "synthetic_gap":
                finding_id = self._node(task_id, "finding", "Synthetic access-control gap",
                                        "synthetic_unreviewed", payload=payload)
                self._edge(task_id, fact_id, finding_id, "proves")
                anchored.append(finding_id)
            if result["phase"] == "evaluation":
                self._edge(task_id, fact_id, self._goal(task_id), "proves")
                self.db.execute("UPDATE tasks SET verdict=? WHERE id=?", (result["verdict"], task_id))
            elif result["phase"] == "verification":  # EXPECTED_PHASE ties this phase to verify_candidate only
                hypothesis_event.record(self, task_id, payload)
            for node_id in anchored:
                for asset_id in assets.values():
                    self.db.execute("INSERT OR IGNORE INTO anchors VALUES(?,?,?,?)",
                                    (task_id, node_id, asset_id, app))
            self.db.execute("UPDATE nodes SET state='completed' WHERE id=?", (intent_id,))
            self._digest(task_id, app)
            self._event(task_id, "writeback", "Measured synthetic evidence and linked graph observations were committed.")
