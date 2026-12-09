"""Reading and creating task rows and their graph nodes."""

from .contracts import (APP, FIXTURES, LIMITS, NO_ROUND_LIMIT, NO_STEP_LIMIT, NO_TIME_LIMIT, PLANNERS,
                        RuntimeFault, decode_json, encode_json, identifier, integer, object_only, text)
from .store_constants import new_id
from tools.run_record import RunRecord
from tools.toolbox.egress import valid_lab_container


class TaskRecordsMixin:
    def _task(self, task_id):
        identifier(task_id)
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise RuntimeFault("Task was not found.", "not_found")
        result = dict(row)
        result["target"] = decode_json(result["target"]) if result["target"] else None
        result["limits"] = list(LIMITS)
        result["owner_acceptance"] = "pending"
        result["target_authorization"] = "not_established"
        return result

    def task(self, task_id):
        with self.lock:
            return self._task(task_id)

    def tasks(self):
        with self.lock:
            return [self._task(row[0]) for row in self.db.execute(
                "SELECT id FROM tasks ORDER BY created_at DESC,id LIMIT 100").fetchall()]

    def _node(self, task_id, kind, label, state, *, tool=None, payload=None):
        node_id = new_id()
        self.db.execute(
            "INSERT INTO nodes(id,task_id,kind,label,state,tool,payload) VALUES(?,?,?,?,?,?,?)",
            (node_id, task_id, kind, label, state, tool, encode_json(payload or {})))
        return node_id

    def _goal(self, task_id):
        return self.db.execute("SELECT id FROM nodes WHERE task_id=? AND kind='goal'",
                               (task_id,)).fetchone()[0]

    def _begin(self, task_id):
        return self.db.execute("SELECT id FROM nodes WHERE task_id=? AND kind='begin'",
                               (task_id,)).fetchone()[0]

    def _edge(self, task_id, source, target, relation):
        self.db.execute("INSERT INTO edges VALUES(?,?,?,?)",
                        (task_id, source, target, relation))

    def create(self, data):
        object_only(data, {"goal", "app", "fixture", "planner"},
                    {"max_seconds", "max_rounds", "max_steps", "target"})
        goal = text(data["goal"], "Goal", 400)
        app = data["app"]
        if not isinstance(app, str) or not APP.fullmatch(app):
            raise RuntimeFault("Application ID must be a short lowercase slug.", "invalid_request")
        if data["fixture"] not in FIXTURES or data["planner"] not in PLANNERS:
            raise RuntimeFault("Choose a registered fixture and planner.", "invalid_request")
        # The three budgets default to 0 = unlimited (pending to limit): we record usage first,
        # then set a real cap once patterns are known. The operator may override any of them.
        seconds = integer(data.get("max_seconds", NO_TIME_LIMIT), "Wall-clock budget", NO_TIME_LIMIT, 86400)
        rounds = integer(data.get("max_rounds", NO_ROUND_LIMIT), "Planner round budget", NO_ROUND_LIMIT, 1000)
        steps = integer(data.get("max_steps", NO_STEP_LIMIT), "Capability attempt budget", NO_STEP_LIMIT, 1000)
        target = data.get("target")
        if target is not None and (not isinstance(target, dict) or set(target) != {"lab_container"}
                                   or not valid_lab_container(target.get("lab_container"))):
            raise RuntimeFault("Target must be {'lab_container': <valid container name>} or absent.",
                               "invalid_request")
        with self.transaction():
            from .dev_lab_auto import DEV_DATA_DIR  # DEV data dir has no local task limit
            if self.root.resolve() != DEV_DATA_DIR and self.db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] >= 100:
                raise RuntimeFault("Local task limit reached. Archive the data directory.")
            record = RunRecord.create(self.root / "runs", "dual-graph-runtime")
            task_id, now = new_id(), self.clock()
            self.db.execute(
                """INSERT INTO tasks(id,app,goal,stage,fixture,planner,status,created_at,
                   updated_at,max_seconds,max_rounds,max_steps,run_id,target)
                   VALUES(?,?,?,?,?,?,'created',?,?,?,?,?,?,?)""",
                (task_id, app, goal, "00_discover", data["fixture"], data["planner"],
                 now, now, seconds, rounds, steps, record.run_id,
                 encode_json(target) if target is not None else None))
            begin_id = self._node(task_id, "begin", "Task begin", "open")
            goal_id = self._node(task_id, "goal", goal, "open", payload={"synthetic": True})
            self._edge(task_id, begin_id, goal_id, "spawns")
            self._event(task_id, "created", "Task created. No application request is available or authorized.")
            return self._task(task_id)
